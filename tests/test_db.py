"""Comprehensive Unit and Concurrency Tests for SQLite Database Engine (PM-121).

Verifies:
1. Schema initialization and table/index creation.
2. Meeting CRUD operations and History ordering.
3. Action CRUD operations, batch creation, and state transitions.
4. Critical PRD §13 rule: Editing an approved action clears approval (resets to pending).
5. Result storage, idempotency, and terminal action state synchronization.
6. Foreign key cascade deletion integrity.
7. Validation guards for invalid statuses, types, and states.
8. Transaction rollback on unhandled exceptions.
9. Concurrent thread safety with WAL mode and busy timeout.
"""

import concurrent.futures
import sqlite3
import tempfile
from pathlib import Path

import pytest

from backend.db import (
    ActionRecord,
    DarnDatabase,
    MeetingRecord,
    ResultRecord,
    create_connection,
    get_db_connection,
    init_db,
)


@pytest.fixture
def temp_db_path(tmp_path: Path) -> Path:
    """Fixture providing a clean temporary file-based SQLite database for each test."""
    db_file = tmp_path / "test_darn.db"
    return db_file


@pytest.fixture
def db(temp_db_path: Path) -> DarnDatabase:
    """Fixture providing an initialized DarnDatabase instance backed by a temporary file."""
    return DarnDatabase(db_path=temp_db_path)


# -----------------------------------------------------------------------------
# 1. Schema & Initialization
# -----------------------------------------------------------------------------

def test_init_db_creates_tables_and_indexes(temp_db_path: Path):
    """Ensure init_db creates meetings, actions, results tables and appropriate indexes."""
    init_db(temp_db_path)

    with get_db_connection(temp_db_path) as conn:
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [row["name"] for row in cursor.fetchall()]
        assert "meetings" in tables
        assert "actions" in tables
        assert "results" in tables

        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' ORDER BY name"
        )
        indexes = [row["name"] for row in cursor.fetchall()]
        assert "idx_actions_meeting_id" in indexes
        assert "idx_actions_state" in indexes
        assert "idx_meetings_created_at" in indexes


def test_init_db_is_idempotent(temp_db_path: Path):
    """Calling init_db multiple times must succeed without error."""
    init_db(temp_db_path)
    init_db(temp_db_path)
    init_db(temp_db_path)


# -----------------------------------------------------------------------------
# 2. Meeting CRUD
# -----------------------------------------------------------------------------

def test_meeting_crud_lifecycle(db: DarnDatabase):
    """Test full meeting lifecycle: create, get, list (History), update status."""
    meeting = db.create_meeting(
        title="Sprint Planning Meeting",
        meeting_date="2026-10-27",
        project_key="TEST",
        transcript="Standup meeting notes: Dakshya is building database persistence.",
        status="processing",
    )

    assert meeting.id.startswith("meet_")
    assert meeting.title == "Sprint Planning Meeting"
    assert meeting.status == "processing"
    assert meeting.project_key == "TEST"

    # Get by ID
    fetched = db.get_meeting(meeting.id)
    assert fetched is not None
    assert fetched.id == meeting.id
    assert fetched.transcript == meeting.transcript

    # Update status to ready with model
    updated = db.update_meeting_status(
        meeting.id,
        status="ready",
        model="groq:qwen/qwen3.8-27b",
    )
    assert updated is not None
    assert updated.status == "ready"
    assert updated.model == "groq:qwen/qwen3.8-27b"
    assert updated.error is None

    # Update status to failed with error
    failed = db.update_meeting_status(
        meeting.id,
        status="failed",
        error="LLM rate limit exhausted",
    )
    assert failed is not None
    assert failed.status == "failed"
    assert failed.error == "LLM rate limit exhausted"


def test_meetings_list_ordered_by_creation_desc(db: DarnDatabase):
    """Meetings history list must return items ordered newest first."""
    m1 = db.create_meeting("Meeting 1", "2026-10-20", "TEST", "Notes 1")
    m2 = db.create_meeting("Meeting 2", "2026-10-21", "TEST", "Notes 2")
    m3 = db.create_meeting("Meeting 3", "2026-10-22", "TEST", "Notes 3")

    meetings = db.list_meetings()
    assert len(meetings) == 3
    # Newest created first
    assert [m.title for m in meetings] == ["Meeting 3", "Meeting 2", "Meeting 1"]


# -----------------------------------------------------------------------------
# 3. Action CRUD & Batch Operations
# -----------------------------------------------------------------------------

def test_action_crud_and_batch_creation(db: DarnDatabase):
    """Test individual and batch action creation linked to a meeting."""
    m = db.create_meeting("Meeting A", "2026-10-27", "TEST", "Notes A")

    # Single action creation
    act1 = db.create_action(
        meeting_id=m.id,
        evidence="Dakshya will build the SQLite persistence module",
        type="create",
        summary="Build SQLite persistence module",
        assignee="Dakshya Hegde",
    )
    assert act1.id.startswith("act_")
    assert act1.meeting_id == m.id
    assert act1.state == "pending"
    assert act1.type == "create"

    # Batch creation
    batch_data = [
        {
            "evidence": "I finished the Jira field mapper yesterday",
            "type": "transition",
            "issue_key": "TEST-101",
            "target_status": "Done",
        },
        {
            "evidence": "I am blocked on the response format",
            "type": "flag_blocker",
            "issue_key": "TEST-102",
            "blocker": "Waiting on AI layer schema",
        },
        {
            "evidence": "Dakshya will take over reliability",
            "type": "update",
            "issue_key": "TEST-103",
            "summary": "Implement reliability layer",
            "assignee": "Dakshya Hegde",
        },
        {
            "evidence": "Invalid action dropped by checks",
            "type": "update",
            "issue_key": "TEST-999",
            "state": "rejected",
            "problem_reason": "TEST-999 is not an existing ticket",
        },
    ]

    all_actions = db.create_actions_batch(m.id, batch_data)
    # Total actions: 1 initial + 4 batch = 5
    assert len(all_actions) == 5

    # Filter excluding rejected
    valid_actions = db.list_actions_for_meeting(m.id, include_rejected=False)
    assert len(valid_actions) == 4
    assert not any(a.state == "rejected" for a in valid_actions)


def test_action_state_transitions(db: DarnDatabase):
    """Test review state transitions (approve, reject)."""
    m = db.create_meeting("Review Meeting", "2026-10-27", "TEST", "Notes")
    action = db.create_action(m.id, "Quote", "create", summary="Task")
    assert action.state == "pending"

    # Approve
    approved = db.update_action_state(action.id, "approved")
    assert approved is not None
    assert approved.state == "approved"

    # Reject
    rejected = db.update_action_state(action.id, "rejected")
    assert rejected is not None
    assert rejected.state == "rejected"


# -----------------------------------------------------------------------------
# 4. Critical PRD §13 Rule: Action Edited After Approval Clears Approval
# -----------------------------------------------------------------------------

def test_action_edit_clears_approval_prd_section_13(db: DarnDatabase):
    """
    CRITICAL PRD §13 REQUIREMENT:
    'Action edited after approval: Approval is cleared and must be given again.'
    Editing an approved action MUST reset its state to 'pending'.
    """
    m = db.create_meeting("Edit Meeting", "2026-10-27", "TEST", "Notes")
    action = db.create_action(m.id, "Original evidence quote", "create", summary="Original summary")

    # 1. Approve action
    approved = db.update_action_state(action.id, "approved")
    assert approved.state == "approved"

    # 2. Edit action field (e.g. modify summary)
    edited = db.update_action_fields(action.id, summary="Updated summary after review")
    assert edited is not None
    assert edited.summary == "Updated summary after review"
    # State MUST be reset to pending!
    assert edited.state == "pending"

    # 3. Editing a pending action keeps it pending
    edited_again = db.update_action_fields(action.id, description="Added description")
    assert edited_again.state == "pending"


# -----------------------------------------------------------------------------
# 5. Result Storage, Idempotency & Action State Synchronization
# -----------------------------------------------------------------------------

def test_result_crud_and_action_state_sync(db: DarnDatabase):
    """Saving result must update the associated action's terminal state (applied/failed)."""
    m = db.create_meeting("Execution Meeting", "2026-10-27", "TEST", "Notes")
    act_success = db.create_action(m.id, "Quote 1", "create", summary="Success task", state="approved")
    act_fail = db.create_action(m.id, "Quote 2", "create", summary="Fail task", state="approved")

    # Record success result
    res_s = db.save_result(
        action_id=act_success.id,
        outcome="success",
        jira_key="TEST-201",
        jira_url="https://jira.example.com/browse/TEST-201",
    )
    assert res_s.outcome == "success"
    assert res_s.jira_key == "TEST-201"

    # Associated action must now be 'applied'
    act_s_updated = db.get_action(act_success.id)
    assert act_s_updated.state == "applied"

    # Record failure result
    res_f = db.save_result(
        action_id=act_fail.id,
        outcome="failed",
        safe_error_code="JIRA_TIMEOUT",
        details={"attempt": 3, "reason": "Gateway timed out"},
    )
    assert res_f.outcome == "failed"
    assert res_f.safe_error_code == "JIRA_TIMEOUT"

    # Associated action must now be 'failed'
    act_f_updated = db.get_action(act_fail.id)
    assert act_f_updated.state == "failed"

    # Query results for meeting
    meeting_results = db.list_results_for_meeting(m.id)
    assert len(meeting_results) == 2
    keys = {r.jira_key for r in meeting_results if r.jira_key}
    assert "TEST-201" in keys


def test_idempotent_result_replacement(db: DarnDatabase):
    """Saving a result twice for the same action must update in place without duplicate error."""
    m = db.create_meeting("Idempotency Meeting", "2026-10-27", "TEST", "Notes")
    act = db.create_action(m.id, "Quote", "create", summary="Task")

    res1 = db.save_result(act.id, outcome="failed", safe_error_code="ERR_TIMEOUT")
    assert res1.outcome == "failed"

    # Retry succeeds and updates result
    res2 = db.save_result(act.id, outcome="success", jira_key="TEST-301")
    assert res2.outcome == "success"
    assert res2.jira_key == "TEST-301"

    # Only one result row exists for this action
    fetched = db.get_result(act.id)
    assert fetched.outcome == "success"
    assert fetched.jira_key == "TEST-301"


# -----------------------------------------------------------------------------
# 6. Foreign Key Cascade Deletion
# -----------------------------------------------------------------------------

def test_cascade_delete_integrity(db: DarnDatabase):
    """Deleting a meeting must cascade delete its linked actions and results."""
    m = db.create_meeting("Meeting to Delete", "2026-10-27", "TEST", "Notes")
    act = db.create_action(m.id, "Quote", "create", summary="Task")
    db.save_result(act.id, outcome="success", jira_key="TEST-401")

    # Verify entities exist
    assert db.get_meeting(m.id) is not None
    assert db.get_action(act.id) is not None
    assert db.get_result(act.id) is not None

    # Delete meeting
    deleted = db.delete_meeting(m.id)
    assert deleted is True

    # Meeting, actions, and results must be gone
    assert db.get_meeting(m.id) is None
    assert db.get_action(act.id) is None
    assert db.get_result(act.id) is None


# -----------------------------------------------------------------------------
# 7. Validation & Error Handling
# -----------------------------------------------------------------------------

def test_invalid_meeting_status_raises_error(db: DarnDatabase):
    with pytest.raises(ValueError, match="Invalid meeting status"):
        db.create_meeting("Title", "2026-10-27", "TEST", "Notes", status="invalid_status")


def test_invalid_action_type_raises_error(db: DarnDatabase):
    m = db.create_meeting("Title", "2026-10-27", "TEST", "Notes")
    with pytest.raises(ValueError, match="Invalid action type"):
        db.create_action(m.id, "Quote", type="invalid_type")


def test_invalid_action_state_raises_error(db: DarnDatabase):
    m = db.create_meeting("Title", "2026-10-27", "TEST", "Notes")
    with pytest.raises(ValueError, match="Invalid action state"):
        db.create_action(m.id, "Quote", type="create", state="invalid_state")


def test_invalid_target_status_raises_error(db: DarnDatabase):
    m = db.create_meeting("Title", "2026-10-27", "TEST", "Notes")
    with pytest.raises(ValueError, match="Invalid target_status"):
        db.create_action(m.id, "Quote", type="transition", target_status="NonExistentStatus")


def test_transaction_rollback_on_failure(temp_db_path: Path):
    """Unhandled exception inside get_db_connection must roll back uncommitted statements."""
    init_db(temp_db_path)

    with pytest.raises(RuntimeError, match="Simulated crash"):
        with get_db_connection(temp_db_path) as conn:
            conn.execute(
                """
                INSERT INTO meetings (id, title, meeting_date, project_key, transcript, status, created_at)
                VALUES ('meet_crash', 'Crash Title', '2026-10-27', 'TEST', 'Notes', 'processing', '2026-10-27T00:00:00Z')
                """
            )
            # Raise exception before exit
            raise RuntimeError("Simulated crash")

    # Verify meet_crash was rolled back
    with get_db_connection(temp_db_path) as conn:
        cursor = conn.execute("SELECT * FROM meetings WHERE id = 'meet_crash'")
        assert cursor.fetchone() is None


# -----------------------------------------------------------------------------
# 8. Thread Safety & Concurrency
# -----------------------------------------------------------------------------

def test_thread_safety_and_concurrency(db: DarnDatabase):
    """Simulate 20 concurrent threads inserting meetings and actions simultaneously."""
    m = db.create_meeting("Concurrent Meeting", "2026-10-27", "TEST", "Shared Notes")

    def worker(worker_id: int):
        # Create an action and update its state
        act = db.create_action(
            meeting_id=m.id,
            evidence=f"Evidence from worker {worker_id}",
            type="create",
            summary=f"Concurrent Task {worker_id}",
            assignee="Dakshya Hegde",
        )
        db.update_action_state(act.id, "approved")
        db.save_result(act.id, outcome="success", jira_key=f"TEST-{1000 + worker_id}")
        return act.id

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(worker, i) for i in range(20)]
        results = [f.result() for f in concurrent.futures.as_completed(futures)]

    assert len(results) == 20

    # Verify all 20 actions and 20 results exist
    actions = db.list_actions_for_meeting(m.id)
    assert len(actions) == 20
    assert all(a.state == "applied" for a in actions)

    results_db = db.list_results_for_meeting(m.id)
    assert len(results_db) == 20


# -----------------------------------------------------------------------------
# 9. PRD v1.1 Schema Migration, Teams Posts & Encrypted Integrations (PM-135)
# -----------------------------------------------------------------------------

def test_v1_0_database_migrates_cleanly_to_v1_1(tmp_path: Path):
    """Existing v1.0 databases without meeting_type/source/source_note_id migrate safely."""
    import sqlite3

    legacy_db = tmp_path / "legacy_v1_0.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.executescript(
        """
        CREATE TABLE meetings (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            meeting_date TEXT NOT NULL,
            project_key TEXT NOT NULL,
            transcript TEXT NOT NULL,
            status TEXT NOT NULL,
            model TEXT,
            created_at TEXT NOT NULL,
            error TEXT
        );
        INSERT INTO meetings (id, title, meeting_date, project_key, transcript, status, created_at)
        VALUES ('meet_old1', 'Legacy Standup', '2026-11-20', 'TEST', 'Old notes', 'ready', '2026-11-20T10:00:00Z');
        """
    )
    conn.commit()
    conn.close()

    # Running DarnDatabase / init_db must add new columns & tables without losing existing data
    migrated = DarnDatabase(db_path=legacy_db)
    old_rec = migrated.get_meeting("meet_old1")
    assert old_rec is not None
    assert old_rec.title == "Legacy Standup"
    assert old_rec.meeting_type == "other"
    assert old_rec.source == "manual"
    assert old_rec.source_note_id is None


def test_meeting_v1_1_fields_and_duplicate_note_lookup(db: DarnDatabase):
    """Meetings store meeting_type, source, source_note_id, and support duplicate lookup."""
    m1 = db.create_meeting(
        title="Wispr Standup",
        meeting_date="2026-12-03",
        project_key="TEST",
        transcript="Summary from Wispr Flow",
        meeting_type="standup",
        source="wispr_flow",
        source_note_id="note_abc123",
    )
    assert m1.meeting_type == "standup"
    assert m1.source == "wispr_flow"
    assert m1.source_note_id == "note_abc123"

    found = db.find_meeting_by_source_note_id("note_abc123")
    assert found is not None and found.id == m1.id
    assert db.find_meeting_by_source_note_id("note_nonexistent") is None

    with pytest.raises(ValueError, match="Invalid meeting_type"):
        db.create_meeting("T", "2026-12-03", "TEST", "Notes", meeting_type="unknown_type")

    with pytest.raises(ValueError, match="Invalid meeting source"):
        db.create_meeting("T", "2026-12-03", "TEST", "Notes", source="zoom")


def test_teams_posts_crud_idempotency_and_cascade(db: DarnDatabase):
    """Teams posts enforce uniqueness per (meeting_id, channel_id), allow retry upsert, and cascade delete."""
    m = db.create_meeting("Sprint Review", "2026-12-03", "TEST", "Notes", meeting_type="sprint_review")

    # Initial failed attempt can be retried/updated on same channel
    failed_post = db.save_teams_post(
        meeting_id=m.id,
        team_id="team_1",
        channel_id="chan_mom",
        safe_error_code="ERR_TIMEOUT",
        details={"reason": "Graph timed out"},
    )
    assert failed_post.message_id is None
    assert failed_post.safe_error_code == "ERR_TIMEOUT"

    # Retry succeeds and overwrites the failed record for (meeting_id, channel_id)
    ok_post = db.save_teams_post(
        meeting_id=m.id,
        team_id="team_1",
        channel_id="chan_mom",
        message_id="msg_999",
        web_url="https://teams.microsoft.com/l/message/chan_mom/msg_999",
        posted_by="nishi@university.edu",
        safe_error_code=None,
    )
    assert ok_post.message_id == "msg_999"
    assert ok_post.web_url.endswith("msg_999")
    assert len(db.list_teams_posts_for_meeting(m.id)) == 1
    assert db.get_teams_post(m.id, "chan_mom").message_id == "msg_999"

    # Cascade delete removes teams_posts when parent meeting is deleted
    assert db.delete_meeting(m.id) is True
    assert db.list_teams_posts_for_meeting(m.id) == []


def test_integrations_encrypted_tokens_survive_restart_and_disconnect(tmp_path: Path, monkeypatch):
    """OAuth tokens are encrypted at rest in SQLite and decrypt cleanly across restarts."""
    from backend.db.crypto import TokenEncryptionError, generate_token_key

    monkeypatch.setenv("DARN_TOKEN_KEY", generate_token_key())
    db_file = tmp_path / "encrypted.db"
    db1 = DarnDatabase(db_path=db_file)

    secret_payload = {"access_token": "super-secret-ms-access", "refresh_token": "super-secret-refresh"}
    rec = db1.save_integration_connection(
        service="microsoft",
        connected_account="arya@university.edu",
        tokens=secret_payload,
        expires_at="2026-12-03T19:00:00Z",
    )
    assert rec.is_connected is True
    assert "super-secret-ms-access" not in (rec.encrypted_tokens or "")
    public_view = rec.to_public_dict()
    assert "encrypted_tokens" not in public_view
    assert public_view["connected"] is True

    # Inspect raw SQLite bytes to ensure plaintext never hits disk
    raw_bytes = db_file.read_bytes()
    assert b"super-secret-ms-access" not in raw_bytes
    assert b"super-secret-refresh" not in raw_bytes

    # Simulated restart with a fresh DarnDatabase instance
    db2 = DarnDatabase(db_path=db_file)
    decrypted = db2.get_integration_tokens("microsoft")
    assert decrypted == secret_payload

    # Wrong key cannot decrypt
    monkeypatch.setenv("DARN_TOKEN_KEY", generate_token_key())
    with pytest.raises(TokenEncryptionError):
        db2.get_integration_tokens("microsoft")

    # Disconnect deletes credentials cleanly
    assert db2.disconnect_integration("microsoft") is True
    assert db2.get_integration("microsoft") is None
    assert db2.get_integration_tokens("microsoft") is None


def test_project_teams_channels_upsert_and_list(db: DarnDatabase):
    """Default Teams team and channel per project save and update cleanly."""
    saved = db.set_project_teams_channel(
        project_key="test",
        team_id="team_darn",
        channel_id="chan_mom",
        team_name="STAI344 Team 03",
        channel_name="Minutes of Meeting",
    )
    assert saved.project_key == "TEST"
    assert saved.channel_name == "Minutes of Meeting"

    # Update existing project channel
    updated = db.set_project_teams_channel(
        project_key="TEST",
        team_id="team_darn",
        channel_id="chan_general",
        team_name="STAI344 Team 03",
        channel_name="General",
    )
    assert updated.channel_id == "chan_general"
    assert db.get_project_teams_channel("TEST").channel_name == "General"
    assert len(db.list_project_teams_channels()) == 1


def test_migrate_pre_v1_2_database_preserves_all_records_and_is_idempotent(tmp_path, monkeypatch):
    """Migrating a pre-v1.2 SQLite DB must add teams_channels & teams_posts.status without losing data."""
    import sqlite3
    from backend.db.connection import init_db
    from backend.db.crypto import encrypt_tokens, generate_token_key

    db_file = tmp_path / "legacy_v1_1.db"
    monkeypatch.setenv("DARN_TOKEN_KEY", generate_token_key())

    # Build a pre-v1.2 database (meetings without v1.1 columns, teams_posts without status, no teams_channels)
    conn = sqlite3.connect(str(db_file))
    conn.executescript(
        """
        CREATE TABLE meetings (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            meeting_date TEXT NOT NULL,
            project_key TEXT NOT NULL,
            transcript TEXT NOT NULL,
            status TEXT NOT NULL,
            model TEXT,
            created_at TEXT NOT NULL,
            error TEXT
        );
        CREATE TABLE actions (
            id TEXT PRIMARY KEY,
            meeting_id TEXT NOT NULL,
            evidence TEXT NOT NULL,
            type TEXT NOT NULL,
            issue_key TEXT,
            summary TEXT,
            description TEXT,
            assignee TEXT,
            target_status TEXT,
            blocker TEXT,
            state TEXT NOT NULL DEFAULT 'pending',
            problem_reason TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE results (
            action_id TEXT PRIMARY KEY,
            outcome TEXT NOT NULL,
            jira_key TEXT,
            jira_url TEXT,
            safe_error_code TEXT,
            applied_at TEXT NOT NULL,
            details TEXT
        );
        CREATE TABLE teams_posts (
            id TEXT PRIMARY KEY,
            meeting_id TEXT NOT NULL,
            team_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            message_id TEXT,
            web_url TEXT,
            posted_by TEXT,
            posted_at TEXT NOT NULL,
            safe_error_code TEXT,
            details TEXT,
            UNIQUE(meeting_id, channel_id)
        );
        CREATE TABLE integrations (
            service TEXT PRIMARY KEY,
            connected_account TEXT,
            encrypted_tokens TEXT,
            expires_at TEXT,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE project_teams_channels (
            project_key TEXT PRIMARY KEY,
            team_id TEXT NOT NULL,
            team_name TEXT,
            channel_id TEXT NOT NULL,
            channel_name TEXT,
            updated_at TEXT NOT NULL
        );
        """
    )
    wispr_cipher = encrypt_tokens({"access_token": "wispr-tok-123"}, db_path=db_file)
    conn.execute(
        "INSERT INTO meetings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("mtg_legacy_1", "Legacy Standup", "2026-12-01", "TEST", "Notes", "applied", "qwen", "2026-12-01T09:00:00Z", None),
    )
    conn.execute(
        "INSERT INTO actions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("act_legacy_1", "mtg_legacy_1", "Quote", "create", None, "Legacy Task", None, "Nishi Kasat", None, None, "applied", None, "2026-12-01T09:00:00Z", "2026-12-01T09:01:00Z"),
    )
    conn.execute(
        "INSERT INTO results VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("act_legacy_1", "success", "TEST-55", "https://jira.example/browse/TEST-55", None, "2026-12-01T09:02:00Z", None),
    )
    conn.execute(
        "INSERT INTO teams_posts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("tpost_1", "mtg_legacy_1", "team_1", "chan_1", "msg_1", "https://teams.example/msg_1", "user", "2026-12-01T09:05:00Z", None, None),
    )
    conn.execute(
        "INSERT INTO integrations VALUES (?, ?, ?, ?, ?)",
        ("wispr_flow", "nishi@example.com", wispr_cipher, None, "2026-12-01T08:00:00Z"),
    )
    conn.execute(
        "INSERT INTO project_teams_channels VALUES (?, ?, ?, ?, ?, ?)",
        ("TEST", "team_1", "DARN", "chan_1", "Minutes", "2026-12-01T08:00:00Z"),
    )
    conn.commit()
    conn.close()

    # Repeated startup migrations must succeed cleanly
    init_db(db_file)
    init_db(db_file)

    migrated = DarnDatabase(db_path=db_file)
    mtg = migrated.get_meeting("mtg_legacy_1")
    assert mtg is not None and mtg.title == "Legacy Standup"
    res = migrated.get_result("act_legacy_1")
    assert res is not None and res.jira_key == "TEST-55"
    posts = migrated.list_teams_posts_for_meeting("mtg_legacy_1")
    assert len(posts) == 1 and posts[0].status == "sent"
    assert migrated.get_integration_tokens("wispr_flow") == {"access_token": "wispr-tok-123"}
    assert migrated.get_project_teams_channel("TEST").channel_id == "chan_1"

    # New v1.2 teams_channels table works on migrated DB
    ch = migrated.add_teams_channel(
        "DARN", "Minutes of Meetings", "https://prod.westus.logic.azure.com/workflows/1"
    )
    assert len(migrated.list_teams_channels()) == 1
    assert migrated.get_teams_channel_webhook_url(ch.channel_id) == "https://prod.westus.logic.azure.com/workflows/1"
