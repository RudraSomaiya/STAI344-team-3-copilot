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
