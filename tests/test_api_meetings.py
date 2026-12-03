import pytest
from fastapi.testclient import TestClient

from backend import store
from backend.main import app
from tests.api_helpers import MEETING, detail, fresh_db, submit  # noqa: F401

client = TestClient(app)
pytestmark = pytest.mark.usefixtures("fresh_db")


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "healthy"}


def test_projects_returns_allowlist():
    r = client.get("/api/v1/projects")
    assert r.status_code == 200
    assert r.json() == ["TEST"]


def test_submit_meeting_returns_202_and_id():
    r = client.post("/api/v1/meetings", json=MEETING)
    assert r.status_code == 202
    assert r.json()["meeting_id"].startswith("meet_")
    assert r.json()["status"] == "processing"  # the work continues in the background
    assert detail(client, r.json()["meeting_id"])["status"] == "ready"


def test_meeting_detail_has_actions_and_problems():
    body = detail(client, submit(client))
    assert body["model"] == "mock"
    assert sorted(a["type"] for a in body["actions"]) == ["create", "transition"]
    assert all(a["state"] == "pending" and a["id"].startswith("act_") for a in body["actions"])
    assert len(body["problems"]) == 1
    assert "not an existing open ticket" in body["problems"][0]["reason"]
    assert body["problems"][0]["action"]["issue_key"] == "TEST-99"
    assert "transcript" not in body  # notes are confidential: never sent back
    assert body["results"] == []


def test_rejected_actions_are_stored_with_their_reason():
    meeting_id = submit(client)
    stored = store.get_db().list_actions_for_meeting(meeting_id)
    dropped = [a for a in stored if a.problem_reason]
    assert len(dropped) == 1
    assert dropped[0].state == "rejected"


def test_data_survives_a_restart():
    meeting_id = submit(client)
    store._snapshots.clear()  # a restart forgets the in-memory ticket list, not the database
    body = detail(client, meeting_id)
    assert body["status"] == "ready" and len(body["actions"]) == 2
    first = body["actions"][0]["id"]
    assert client.post(f"/api/v1/actions/{first}/approve").status_code == 200


def test_history_lists_meetings_newest_first():
    first = submit(client, title="First meeting")
    second = submit(client, title="Second meeting")
    r = client.get("/api/v1/meetings")
    assert r.status_code == 200
    assert [m["id"] for m in r.json()] == [second, first]
    assert r.json()[0]["status"] == "ready"
    assert "transcript" not in r.json()[0]


def test_ai_failure_marks_meeting_failed_and_stores_no_actions(monkeypatch):
    def broken(**kwargs):
        raise RuntimeError("all models failed")
    monkeypatch.setattr("backend.services.meeting_processor.analyze", broken)
    body = detail(client, submit(client))
    assert body["status"] == "failed"
    assert body["error"] == "AI processing failed"
    assert body["actions"] == []


def test_notes_with_nothing_actionable_give_an_empty_list():
    body = detail(client, submit(client, transcript="..."))
    assert body["status"] == "ready"
    assert body["actions"] == []


def test_project_not_allowed_returns_400_in_standard_format():
    r = client.post("/api/v1/meetings", json={**MEETING, "project_key": "PM"})
    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == "BAD_REQUEST"
    assert error["request_id"]
    assert r.headers["X-Request-ID"] == error["request_id"]


def test_project_key_is_not_case_sensitive():
    assert client.post("/api/v1/meetings", json={**MEETING, "project_key": "test"}).status_code == 202


@pytest.mark.parametrize("change", [
    {"transcript": ""}, {"transcript": "     "}, {"transcript": "a" * 15001},
    {"meeting_date": "not-a-date"}, {"title": "Hi"},
])
def test_invalid_submissions_return_422(change):
    r = client.post("/api/v1/meetings", json={**MEETING, **change})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_meeting_returns_404():
    r = client.get("/api/v1/meetings/meet_nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_nothing_actionable_says_so():
    body = detail(client, submit(client, transcript="..."))
    assert body["status"] == "ready" and body["actions"] == []
    assert "Nothing actionable" in body["message"]
    assert detail(client, submit(client))["message"] is None


def test_a_failed_meeting_can_be_retried(monkeypatch):
    from backend.ai_pipeline import analyze as real_analyze
    attempts = {"n": 0}

    def fails_once(**kwargs):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise RuntimeError("all models failed")
        return real_analyze(**kwargs)

    monkeypatch.setattr("backend.services.meeting_processor.analyze", fails_once)
    meeting_id = submit(client)
    assert detail(client, meeting_id)["status"] == "failed"

    r = client.post(f"/api/v1/meetings/{meeting_id}/retry")
    assert r.status_code == 202 and r.json()["status"] == "processing"
    body = detail(client, meeting_id)
    assert body["status"] == "ready" and body["error"] is None
    assert len(body["actions"]) == 2


def test_only_a_failed_meeting_can_be_retried():
    meeting_id = submit(client)
    assert client.post(f"/api/v1/meetings/{meeting_id}/retry").status_code == 409
    assert client.post("/api/v1/meetings/meet_nope/retry").status_code == 404
