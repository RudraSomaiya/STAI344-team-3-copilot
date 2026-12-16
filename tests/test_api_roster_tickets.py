"""API tests for GET /api/v1/projects/{key}/roster and GET /api/v1/meetings/{id}/tickets."""

from fastapi.testclient import TestClient

from backend.main import app
from tests.api_helpers import fresh_db, submit  # noqa: F401

client = TestClient(app)


def test_project_roster_returns_configured_members_and_enforces_allowlist(fresh_db):
    r = client.get("/api/v1/projects/TEST/roster")
    assert r.status_code == 200
    roster = r.json()
    assert isinstance(roster, list)
    assert len(roster) > 0

    # Case-insensitive project key lookup
    r_lower = client.get("/api/v1/projects/test/roster")
    assert r_lower.status_code == 200
    assert r_lower.json() == roster

    # Disallowed / unknown projects are rejected
    for bad_key in ("PM", "UNKNOWN"):
        bad = client.get(f"/api/v1/projects/{bad_key}/roster")
        assert bad.status_code == 404
        assert bad.json()["error"]["code"] == "PROJECT_NOT_FOUND"


def test_meeting_tickets_returns_eligible_open_tickets_and_handles_missing_meeting(fresh_db):
    missing = client.get("/api/v1/meetings/nonexistent-meeting/tickets")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"

    meeting_id = submit(client)
    r = client.get(f"/api/v1/meetings/{meeting_id}/tickets")
    assert r.status_code == 200
    tickets = r.json()
    assert isinstance(tickets, list)
    assert len(tickets) > 0
    for item in tickets:
        assert set(item.keys()) == {"key", "summary", "status", "assignee"}
        assert item["status"] != "Done"
    keys = [item["key"] for item in tickets]
    assert keys == sorted(keys)
