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
# After submitting MEETING: action 1 is a transition on TEST-1, action 2 is a create.


@pytest.fixture(autouse=True)
def meeting_with_actions():
    store.meetings_db.clear()
    store.actions_db.clear()
    store.meeting_ids = count(1)
    store.action_ids = count(1)
    client.post("/api/v1/meetings", json=MEETING)
    yield


def test_approve_pending_action():
    r = client.post("/api/v1/actions/1/approve")
    assert r.status_code == 200
    assert r.json()["action"]["state"] == "approved"


def test_approve_twice_returns_409():
    client.post("/api/v1/actions/1/approve")
    r = client.post("/api/v1/actions/1/approve")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATE"


def test_reject_pending_action():
    r = client.post("/api/v1/actions/2/reject")
    assert r.status_code == 200
    assert r.json()["action"]["state"] == "rejected"


def test_reject_twice_returns_409():
    client.post("/api/v1/actions/2/reject")
    assert client.post("/api/v1/actions/2/reject").status_code == 409


def test_reject_after_approve_is_allowed():
    client.post("/api/v1/actions/1/approve")
    r = client.post("/api/v1/actions/1/reject")
    assert r.status_code == 200
    assert r.json()["action"]["state"] == "rejected"


def test_cannot_approve_rejected_action():
    client.post("/api/v1/actions/2/reject")
    assert client.post("/api/v1/actions/2/approve").status_code == 409


def test_edit_assignee_on_roster():
    r = client.patch("/api/v1/actions/2", json={"assignee": "Arya"})
    assert r.status_code == 200
    assert r.json()["action"]["assignee"] == "Arya"
    assert r.json()["action"]["state"] == "pending"


def test_edit_assignee_not_on_roster_returns_422():
    r = client.patch("/api/v1/actions/2", json={"assignee": "Bob"})
    assert r.status_code == 422
    assert "roster" in r.json()["error"]["message"]


def test_edit_unknown_ticket_returns_422():
    r = client.patch("/api/v1/actions/1", json={"issue_key": "TEST-77"})
    assert r.status_code == 422


def test_edit_transition_to_same_status_returns_422():
    r = client.patch("/api/v1/actions/1", json={"target_status": "To Do"})
    assert r.status_code == 422


def test_edit_after_approval_clears_approval():
    client.post("/api/v1/actions/1/approve")
    r = client.patch("/api/v1/actions/1", json={"target_status": "In Review"})
    assert r.status_code == 200
    assert r.json()["action"]["target_status"] == "In Review"
    assert r.json()["action"]["state"] == "pending"


def test_edit_rejected_action_returns_409():
    client.post("/api/v1/actions/2/reject")
    r = client.patch("/api/v1/actions/2", json={"assignee": "Arya"})
    assert r.status_code == 409


def test_edit_without_changes_returns_400():
    r = client.patch("/api/v1/actions/2", json={})
    assert r.status_code == 400


def test_unknown_action_returns_404_everywhere():
    assert client.post("/api/v1/actions/99/approve").status_code == 404
    assert client.post("/api/v1/actions/99/reject").status_code == 404
    assert client.patch("/api/v1/actions/99", json={"assignee": "Arya"}).status_code == 404


def test_first_name_is_stored_as_the_full_roster_name():
    r = client.patch("/api/v1/actions/2", json={"assignee": "nishi"})
    assert r.status_code == 200
    assert r.json()["action"]["assignee"] == "Nishi Kasat"
