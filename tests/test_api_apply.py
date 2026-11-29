"""POST /meetings/{id}/apply, run against Dakshya's real JiraIssueService with his
offline mock of the Jira MCP server (tests/conftest.py)."""
from itertools import count

import pytest
from fastapi.testclient import TestClient

from backend import store
from backend.jira.config import JiraConfig
from backend.main import app
from backend.services import jira_gateway
from backend.services.jira_gateway import get_jira_service

client = TestClient(app)

MEETING = {
    "title": "Standup",
    "meeting_date": "2026-11-20",
    "project_key": "TEST",
    "transcript": "I started the API endpoint design this morning. Nishi will build the review screen.",
}
# After submitting MEETING: action 1 moves TEST-1 to In Progress, action 2 creates a ticket.


def reset_store():
    store.meetings_db.clear()
    store.actions_db.clear()
    store.results_db.clear()
    store.meeting_ids = count(1)
    store.action_ids = count(1)


@pytest.fixture
def jira(jira_service, mock_transport):
    reset_store()
    mock_transport.issues["TEST-1"] = {
        "key": "TEST-1", "summary": "Design the Copilot API endpoints", "status": {"name": "To Do"},
        "issuetype": {"name": "Task"}, "labels": [], "comments": [], "assignee": None, "description": None}
    app.dependency_overrides[get_jira_service] = lambda: jira_service
    client.post("/api/v1/meetings", json=MEETING)
    yield mock_transport
    app.dependency_overrides.clear()


def approve(*ids):
    for action_id in ids:
        assert client.post(f"/api/v1/actions/{action_id}/approve").status_code == 200


def writes(transport):
    return [n for n, _ in transport.call_history if n in
            ("jira_create_issue", "jira_update_issue", "jira_transition_issue", "jira_add_comment")]


def test_approved_actions_are_written_to_jira_and_confirmed(jira):
    approve(1, 2)
    r = client.post("/api/v1/meetings/1/apply")
    assert r.status_code == 200
    results = {x["action_id"]: x for x in r.json()["results"]}
    assert results[1]["outcome"] == "success" and results[1]["jira_key"] == "TEST-1"
    assert results[2]["outcome"] == "success" and results[2]["jira_key"].startswith("TEST-")
    assert results[2]["jira_url"].endswith(results[2]["jira_key"])
    assert jira.issues["TEST-1"]["status"] == {"name": "In Progress"}
    assert results[2]["jira_key"] in jira.issues

    body = client.get("/api/v1/meetings/1").json()
    assert body["status"] == "applied"
    assert [a["state"] for a in body["actions"]] == ["applied", "applied"]
    assert len(body["results"]) == 2


def test_only_approved_actions_are_sent(jira):
    approve(1)
    r = client.post("/api/v1/meetings/1/apply")
    assert [x["action_id"] for x in r.json()["results"]] == [1]
    assert "jira_create_issue" not in [n for n, _ in jira.call_history]
    body = client.get("/api/v1/meetings/1").json()
    assert body["actions"][1]["state"] == "pending"
    assert body["status"] == "ready"  # an action still waits for review


def test_applying_twice_runs_nothing_again(jira):
    approve(1, 2)
    first = client.post("/api/v1/meetings/1/apply").json()
    sent = len(jira.call_history)
    second = client.post("/api/v1/meetings/1/apply")
    assert second.status_code == 200
    assert second.json()["results"] == first["results"]
    assert len(jira.call_history) == sent


def test_nothing_approved_returns_409(jira):
    r = client.post("/api/v1/meetings/1/apply")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "ACTION_NOT_APPROVED"
    assert writes(jira) == []


def test_one_failed_action_does_not_stop_the_others(jira):
    jira.fail_create = True
    approve(1, 2)
    r = client.post("/api/v1/meetings/1/apply")
    results = {x["action_id"]: x for x in r.json()["results"]}
    assert results[1]["outcome"] == "success"
    assert results[2]["outcome"] == "failed"
    assert results[2]["error_code"]
    states = [a["state"] for a in client.get("/api/v1/meetings/1").json()["actions"]]
    assert states == ["applied", "failed"]


def test_an_applied_action_can_no_longer_be_edited(jira):
    approve(1)
    client.post("/api/v1/meetings/1/apply")
    assert client.patch("/api/v1/actions/1", json={"target_status": "Done"}).status_code == 409


def test_unknown_meeting_returns_404(jira):
    assert client.post("/api/v1/meetings/99/apply").status_code == 404


def test_failed_meeting_cannot_be_applied(jira):
    store.meetings_db[1]["status"] = "failed"
    assert client.post("/api/v1/meetings/1/apply").status_code == 409


def test_without_jira_mode_apply_explains_what_is_missing(monkeypatch):
    reset_store()
    monkeypatch.delenv("JIRA_MODE", raising=False)
    r = client.post("/api/v1/meetings/1/apply")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "JIRA_NOT_CONFIGURED"


def test_missing_jira_settings_are_named_but_never_their_values(monkeypatch):
    reset_store()
    monkeypatch.setenv("JIRA_MODE", "real")
    monkeypatch.setattr(JiraConfig, "from_env", classmethod(lambda cls, env_path=None: JiraConfig()))
    jira_gateway._build_service.cache_clear()
    r = client.post("/api/v1/meetings/1/apply")
    assert r.status_code == 503
    assert "JIRA_API_TOKEN" in r.json()["error"]["message"]
