"""Unit and Integration Tests for Apply Execution Route (PM-124 / PRD §9.3 & §9.4).

Verifies:
1. POST /api/v1/meetings/{id}/apply executes approved actions and updates database state.
2. Only 'approved' actions are applied; 'pending' and 'rejected' are strictly ignored.
3. Unified PRD §9.3 error responses (404 not found, 403 disallowed project, 400 not approved).
4. Idempotent re-execution (replays stored results without re-calling Jira MCP).
5. Partial batch resilience (failed actions do not halt other approved actions).
6. Request ID tracing via X-Request-ID header.
"""

from __future__ import annotations

from typing import Generator
import pytest
from fastapi.testclient import TestClient

from backend.db.repository import DarnDatabase
from backend.db.result_store import SqliteActionResultStore
from backend.jira.client import JiraMcpClient
from backend.jira.config import JiraConfig
from backend.jira.service import JiraIssueService
from backend.main import app
from backend.routes.apply import get_db, get_jira_service
from tests.conftest import MockMcpTransport


@pytest.fixture
def test_db(tmp_path) -> DarnDatabase:
    """Provides an isolated SQLite database per test."""
    db_file = tmp_path / "test_apply.db"
    return DarnDatabase(db_path=db_file)


@pytest.fixture
def apply_client(test_db: DarnDatabase, jira_config: JiraConfig, mock_transport: MockMcpTransport) -> Generator[TestClient, None, None]:
    """TestClient configured with dependency overrides for SQLite and mock Jira service."""
    client = JiraMcpClient(config=jira_config, transport=mock_transport)
    result_store = SqliteActionResultStore(db=test_db)
    service = JiraIssueService(config=jira_config, client=client, result_store=result_store)

    app.dependency_overrides[get_db] = lambda: test_db
    app.dependency_overrides[get_jira_service] = lambda: service

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_apply_meeting_not_found_returns_404(apply_client: TestClient):
    """Test applying actions for a nonexistent meeting returns 404 with unified error format."""
    resp = apply_client.post("/api/v1/meetings/meeting-nonexistent-999/apply")
    assert resp.status_code == 404
    data = resp.json()
    assert "error" in data
    assert data["error"]["code"] == "MEETING_NOT_FOUND"
    assert "meeting-nonexistent-999" in data["error"]["message"]
    assert "request_id" in data["error"]


def test_apply_disallowed_project_returns_403(apply_client: TestClient, test_db: DarnDatabase):
    """Test meeting tied to disallowed project (e.g. 'PM') is blocked by project guard."""
    meeting = test_db.create_meeting(
        title="Unauthorized PM Meeting",
        meeting_date="2026-10-27",
        project_key="PM",
        transcript="Discussing PM tickets",
    )
    test_db.create_action(
        meeting_id=meeting.id,
        evidence="Discussing PM tickets",
        type="create",
        summary="Create PM ticket",
        state="approved",
    )

    resp = apply_client.post(f"/api/v1/meetings/{meeting.id}/apply")
    assert resp.status_code == 403
    data = resp.json()
    assert "error" in data
    assert data["error"]["code"] == "ERR_PROJECT_NOT_ALLOWLISTED"
    assert "PM" in data["error"]["message"]


def test_apply_no_approved_actions_returns_400(apply_client: TestClient, test_db: DarnDatabase):
    """Test applying when meeting has only pending or rejected actions returns 400."""
    meeting = test_db.create_meeting(
        title="Standup",
        meeting_date="2026-10-27",
        project_key="TEST",
        transcript="Meeting transcript",
    )
    test_db.create_action(
        meeting_id=meeting.id,
        evidence="Sentence one",
        type="create",
        summary="Pending task",
        state="pending",
    )
    test_db.create_action(
        meeting_id=meeting.id,
        evidence="Sentence two",
        type="create",
        summary="Rejected task",
        state="rejected",
    )

    resp = apply_client.post(f"/api/v1/meetings/{meeting.id}/apply")
    assert resp.status_code == 400
    data = resp.json()
    assert "error" in data
    assert data["error"]["code"] == "ACTION_NOT_APPROVED"


def test_apply_successful_batch_execution(apply_client: TestClient, test_db: DarnDatabase, mock_transport: MockMcpTransport):
    """Test applying approved actions successfully calls Jira and updates database."""
    meeting = test_db.create_meeting(
        title="Sprint Planning",
        meeting_date="2026-10-27",
        project_key="TEST",
        transcript="Dakshya will build API. Transition TEST-50 to In Progress.",
    )
    # Pre-populate TEST-50 in mock Jira for transition
    mock_transport.issues["TEST-50"] = {
        "key": "TEST-50",
        "summary": "Existing ticket",
        "status": {"name": "To Do"},
        "issuetype": {"name": "Task"},
        "labels": [],
        "comments": [],
    }

    # Action 1: Create task (approved)
    act1 = test_db.create_action(
        meeting_id=meeting.id,
        evidence="Dakshya will build API.",
        type="create",
        summary="Build API routes",
        assignee="Dakshya Hegde",
        state="approved",
    )

    # Action 2: Transition task (approved)
    act2 = test_db.create_action(
        meeting_id=meeting.id,
        evidence="Transition TEST-50 to In Progress.",
        type="transition",
        issue_key="TEST-50",
        target_status="In Progress",
        state="approved",
    )

    # Action 3: Pending task (should NOT be applied)
    act3 = test_db.create_action(
        meeting_id=meeting.id,
        evidence="Pending thought",
        type="create",
        summary="Ignore me for now",
        state="pending",
    )

    resp = apply_client.post(f"/api/v1/meetings/{meeting.id}/apply")
    assert resp.status_code == 200
    data = resp.json()

    assert data["meeting_id"] == meeting.id
    assert data["project_key"] == "TEST"
    assert data["total_approved"] == 2
    assert data["applied_count"] == 2
    assert data["failed_count"] == 0
    assert len(data["results"]) == 2

    # Verify database state updates
    rec1 = test_db.get_action(act1.id)
    rec2 = test_db.get_action(act2.id)
    rec3 = test_db.get_action(act3.id)

    assert rec1.state == "applied"
    assert rec2.state == "applied"
    assert rec3.state == "pending"  # untouched

    # Verify result records saved in DB
    res1 = test_db.get_result(act1.id)
    assert res1 is not None
    assert res1.outcome == "success"
    assert res1.jira_key is not None

    res2 = test_db.get_result(act2.id)
    assert res2 is not None
    assert res2.outcome == "success"

    # Verify meeting status updated
    updated_meeting = test_db.get_meeting(meeting.id)
    assert updated_meeting.status == "applied"


def test_apply_idempotent_replay(apply_client: TestClient, test_db: DarnDatabase, mock_transport: MockMcpTransport):
    """Test calling /apply a second time replays stored results with zero extra MCP calls."""
    meeting = test_db.create_meeting(
        title="Idempotency Test",
        meeting_date="2026-10-27",
        project_key="TEST",
        transcript="Test replay",
    )
    act = test_db.create_action(
        meeting_id=meeting.id,
        evidence="Test replay",
        type="create",
        summary="Create ticket once",
        state="approved",
    )

    # 1. First execution
    resp1 = apply_client.post(f"/api/v1/meetings/{meeting.id}/apply")
    assert resp1.status_code == 200
    calls_after_first = len(mock_transport.call_history)
    assert calls_after_first > 0

    # 2. Second execution (replay)
    resp2 = apply_client.post(f"/api/v1/meetings/{meeting.id}/apply")
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert data2["applied_count"] == 1
    assert data2["results"][0]["action_id"] == act.id

    # ZERO extra Jira MCP calls
    assert len(mock_transport.call_history) == calls_after_first


def test_apply_partial_batch_failure_resilience(apply_client: TestClient, test_db: DarnDatabase, mock_transport: MockMcpTransport):
    """Test partial failure: one invalid action does not prevent valid approved actions from applying."""
    meeting = test_db.create_meeting(
        title="Partial Failure Meeting",
        meeting_date="2026-10-27",
        project_key="TEST",
        transcript="Notes with one valid and one invalid action",
    )

    # Action 1: Valid create (will succeed)
    act1 = test_db.create_action(
        meeting_id=meeting.id,
        evidence="Valid action",
        type="create",
        summary="Good ticket",
        state="approved",
    )

    # Action 2: Invalid transition to non-existent issue (will fail)
    act2 = test_db.create_action(
        meeting_id=meeting.id,
        evidence="Invalid action",
        type="transition",
        issue_key="TEST-99999",  # does not exist in mock transport
        target_status="Done",
        state="approved",
    )

    resp = apply_client.post(f"/api/v1/meetings/{meeting.id}/apply")
    assert resp.status_code == 200
    data = resp.json()

    assert data["total_approved"] == 2
    assert data["applied_count"] == 1
    assert data["failed_count"] == 1

    r1 = next(r for r in data["results"] if r["action_id"] == act1.id)
    r2 = next(r for r in data["results"] if r["action_id"] == act2.id)

    assert r1["outcome"] == "success"
    assert r2["outcome"] == "failed"

    # Action states in DB reflect outcomes
    assert test_db.get_action(act1.id).state == "applied"
    assert test_db.get_action(act2.id).state == "failed"


def test_apply_request_id_tracing(apply_client: TestClient):
    """Verify custom X-Request-ID is preserved in error envelopes."""
    custom_id = "req_custom_tracer_999"
    resp = apply_client.post(
        "/api/v1/meetings/nonexistent-meeting/apply",
        headers={"X-Request-ID": custom_id},
    )
    assert resp.status_code == 404
    data = resp.json()
    assert data["error"]["request_id"] == custom_id
