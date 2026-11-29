from itertools import count

import pytest
from fastapi.testclient import TestClient

from backend import store
from backend.main import app

client = TestClient(app)

MEETING = {
    "title": "Standup",
    "meeting_date": "2026-11-20",
    "project_key": "TEST",
    "transcript": "I started the API endpoint design this morning. Nishi will build the review screen.",
}


@pytest.fixture(autouse=True)
def clean_store():
    store.meetings_db.clear()
    store.actions_db.clear()
    store.meeting_ids = count(1)
    store.action_ids = count(1)
    yield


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
    assert r.json()["meeting_id"] == 1
    assert r.json()["status"] == "processing"  # the work continues in the background
    assert client.get("/api/v1/meetings/1").json()["status"] == "ready"


def test_ai_failure_marks_meeting_failed_and_stores_no_actions(monkeypatch):
    def broken(**kwargs):
        raise RuntimeError("all models failed")
    monkeypatch.setattr("backend.services.meeting_processor.analyze", broken)
    client.post("/api/v1/meetings", json=MEETING)
    body = client.get("/api/v1/meetings/1").json()
    assert body["status"] == "failed"
    assert body["error"] == "AI processing failed"
    assert body["actions"] == []


def test_notes_with_nothing_actionable_give_an_empty_list():
    client.post("/api/v1/meetings", json={**MEETING, "transcript": "..."})
    body = client.get("/api/v1/meetings/1").json()
    assert body["status"] == "ready"
    assert body["actions"] == []


def test_meeting_detail_has_actions_and_problems():
    client.post("/api/v1/meetings", json=MEETING)
    r = client.get("/api/v1/meetings/1")
    assert r.status_code == 200
    body = r.json()
    assert body["model"] == "mock"
    assert len(body["actions"]) == 2
    assert all(a["state"] == "pending" for a in body["actions"])
    assert len(body["problems"]) == 1
    assert "not an existing open ticket" in body["problems"][0]["reason"]
    assert "transcript" not in body  # notes are confidential: never sent back


def test_history_lists_meetings():
    client.post("/api/v1/meetings", json=MEETING)
    r = client.get("/api/v1/meetings")
    assert r.status_code == 200
    assert r.json()[0]["title"] == "Standup"
    assert r.json()[0]["status"] == "ready"
    assert "transcript" not in r.json()[0]


def test_project_not_allowed_returns_400_in_standard_format():
    r = client.post("/api/v1/meetings", json={**MEETING, "project_key": "PM"})
    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == "BAD_REQUEST"
    assert error["request_id"]
    assert r.headers["X-Request-ID"] == error["request_id"]


def test_empty_transcript_returns_422():
    r = client.post("/api/v1/meetings", json={**MEETING, "transcript": ""})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_whitespace_only_transcript_returns_422():
    r = client.post("/api/v1/meetings", json={**MEETING, "transcript": "     "})
    assert r.status_code == 422


def test_transcript_over_15000_characters_returns_422():
    r = client.post("/api/v1/meetings", json={**MEETING, "transcript": "a" * 15001})
    assert r.status_code == 422


def test_invalid_date_returns_422():
    r = client.post("/api/v1/meetings", json={**MEETING, "meeting_date": "not-a-date"})
    assert r.status_code == 422


def test_unknown_meeting_returns_404():
    r = client.get("/api/v1/meetings/99")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"
