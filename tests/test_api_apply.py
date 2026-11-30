"""POST /meetings/{id}/apply, run against Dakshya's real JiraIssueService with his offline
mock of the Jira MCP server (tests/conftest.py) and his SQLite result store."""
import pytest
from fastapi.testclient import TestClient

from backend import store
from backend.db.result_store import SqliteActionResultStore
from backend.jira.config import JiraConfig
from backend.jira.service import JiraIssueService
from backend.main import app
from backend.services import jira_gateway
from backend.services.jira_gateway import get_jira_service
from tests.api_helpers import actions_by_type, detail, fresh_db, submit  # noqa: F401

client = TestClient(app)


def new_service(jira_config, jira_client):
    return JiraIssueService(jira_config, jira_client, result_store=SqliteActionResultStore())


@pytest.fixture
def jira(fresh_db, jira_config, jira_client, mock_transport):
    mock_transport.issues["TEST-1"] = {
        "key": "TEST-1", "summary": "Design the Copilot API endpoints", "status": {"name": "To Do"},
        "issuetype": {"name": "Task"}, "labels": [], "comments": [], "assignee": None, "description": None}
    service = new_service(jira_config, jira_client)
    app.dependency_overrides[get_jira_service] = lambda: service
    mock_transport.meeting_id = submit(client)
    mock_transport.actions = actions_by_type(client, mock_transport.meeting_id)
    mock_transport.new_service = lambda: new_service(jira_config, jira_client)
    yield mock_transport
    app.dependency_overrides.clear()


def approve(*actions):
    for action in actions:
        assert client.post(f"/api/v1/actions/{action['id']}/approve").status_code == 200


def apply(jira):
    return client.post(f"/api/v1/meetings/{jira.meeting_id}/apply")


def writes(transport):
    return [n for n, _ in transport.call_history if n in
            ("jira_create_issue", "jira_update_issue", "jira_transition_issue", "jira_add_comment")]


def test_approved_actions_are_written_to_jira_and_confirmed(jira):
    approve(jira.actions["transition"], jira.actions["create"])
    r = apply(jira)
    assert r.status_code == 200
    body = r.json()
    assert (body["total_approved"], body["applied_count"], body["failed_count"]) == (2, 2, 0)
    assert body["project_key"] == "TEST"
    results = {x["action_type"]: x for x in body["results"]}
    assert results["transition"]["outcome"] == "success" and results["transition"]["jira_key"] == "TEST-1"
    assert results["transition"]["verified_readback"] is True
    assert results["create"]["jira_key"].startswith("TEST-")
    assert results["create"]["jira_url"].endswith(results["create"]["jira_key"])
    assert jira.issues["TEST-1"]["status"] == {"name": "In Progress"}
    assert results["create"]["jira_key"] in jira.issues

    meeting = detail(client, jira.meeting_id)
    assert meeting["status"] == "applied"
    assert sorted(a["state"] for a in meeting["actions"]) == ["applied", "applied"]
    assert len(meeting["results"]) == 2


def test_only_approved_actions_are_sent(jira):
    approve(jira.actions["transition"])
    body = apply(jira).json()
    assert [x["action_type"] for x in body["results"]] == ["transition"]
    assert "jira_create_issue" not in [n for n, _ in jira.call_history]
    meeting = detail(client, jira.meeting_id)
    assert {a["type"]: a["state"] for a in meeting["actions"]} == {"transition": "applied", "create": "pending"}
    assert meeting["status"] == "ready"  # an action still waits for review


def test_applying_twice_runs_nothing_again(jira):
    approve(jira.actions["transition"], jira.actions["create"])
    first = apply(jira).json()
    sent = len(jira.call_history)
    second = apply(jira)
    assert second.status_code == 200
    assert second.json()["results"] == first["results"]
    assert len(jira.call_history) == sent


def test_an_action_written_before_a_crash_is_never_written_twice(jira):
    """Jira was written, then the server died before the action was marked applied."""
    approve(jira.actions["create"])
    apply(jira)
    sent = len(jira.call_history)
    store.get_db().update_action_state(jira.actions["create"]["id"], "approved")  # state lost in the crash
    app.dependency_overrides[get_jira_service] = lambda: jira.new_service()       # a restarted server
    r = apply(jira)
    assert r.status_code == 200 and r.json()["applied_count"] == 1
    assert len(jira.call_history) == sent  # the stored result was returned, Jira was not called
    assert store.get_db().get_action(jira.actions["create"]["id"]).state == "applied"


def test_nothing_approved_returns_400(jira):
    r = apply(jira)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "ACTION_NOT_APPROVED"
    assert writes(jira) == []


def test_one_failed_action_does_not_stop_the_others(jira):
    jira.fail_create = True
    approve(jira.actions["transition"], jira.actions["create"])
    body = apply(jira).json()
    assert (body["applied_count"], body["failed_count"]) == (1, 1)
    results = {x["action_type"]: x for x in body["results"]}
    assert results["transition"]["outcome"] == "success"
    assert results["create"]["outcome"] == "failed"
    assert results["create"]["safe_error_code"] and results["create"]["error"]
    states = {a["type"]: a["state"] for a in detail(client, jira.meeting_id)["actions"]}
    assert states == {"transition": "applied", "create": "failed"}


def test_an_applied_action_can_no_longer_be_edited(jira):
    approve(jira.actions["transition"])
    apply(jira)
    r = client.patch(f"/api/v1/actions/{jira.actions['transition']['id']}", json={"target_status": "Done"})
    assert r.status_code == 409


def test_unknown_meeting_returns_404(jira):
    assert client.post("/api/v1/meetings/meet_nope/apply").status_code == 404


def test_failed_meeting_cannot_be_applied(jira):
    store.get_db().update_meeting_status(jira.meeting_id, "failed", error="AI processing failed")
    assert apply(jira).status_code == 409


def test_without_jira_mode_apply_explains_what_is_missing(fresh_db):
    r = client.post("/api/v1/meetings/meet_any/apply")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "JIRA_NOT_CONFIGURED"


def test_missing_jira_settings_are_named_but_never_their_values(fresh_db, monkeypatch):
    monkeypatch.setenv("JIRA_MODE", "real")
    monkeypatch.setattr(JiraConfig, "from_env", classmethod(lambda cls, env_path=None: JiraConfig()))
    jira_gateway._build_service.cache_clear()
    r = client.post("/api/v1/meetings/meet_any/apply")
    assert r.status_code == 503
    assert "JIRA_API_TOKEN" in r.json()["error"]["message"]
