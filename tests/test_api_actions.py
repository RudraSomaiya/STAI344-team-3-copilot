import pytest
from fastapi.testclient import TestClient

from backend import store
from backend.main import app
from tests.api_helpers import actions_by_type, fresh_db, submit  # noqa: F401

client = TestClient(app)
pytestmark = pytest.mark.usefixtures("fresh_db")


@pytest.fixture
def ids():
    """Ids of the two actions the mock AI proposes: a transition on TEST-1 and a new ticket."""
    meeting_id = submit(client)
    found = actions_by_type(client, meeting_id)
    return found["transition"]["id"], found["create"]["id"]


def test_approve_pending_action(ids):
    r = client.post(f"/api/v1/actions/{ids[0]}/approve")
    assert r.status_code == 200
    assert r.json()["action"]["state"] == "approved"


def test_approve_twice_returns_409(ids):
    client.post(f"/api/v1/actions/{ids[0]}/approve")
    r = client.post(f"/api/v1/actions/{ids[0]}/approve")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATE"


def test_reject_pending_action(ids):
    r = client.post(f"/api/v1/actions/{ids[1]}/reject")
    assert r.status_code == 200
    assert r.json()["action"]["state"] == "rejected"


def test_reject_twice_returns_409(ids):
    client.post(f"/api/v1/actions/{ids[1]}/reject")
    assert client.post(f"/api/v1/actions/{ids[1]}/reject").status_code == 409


def test_reject_after_approve_is_allowed(ids):
    client.post(f"/api/v1/actions/{ids[0]}/approve")
    r = client.post(f"/api/v1/actions/{ids[0]}/reject")
    assert r.status_code == 200
    assert r.json()["action"]["state"] == "rejected"


def test_cannot_approve_rejected_action(ids):
    client.post(f"/api/v1/actions/{ids[1]}/reject")
    assert client.post(f"/api/v1/actions/{ids[1]}/approve").status_code == 409


def test_the_state_is_stored_in_the_database(ids):
    client.post(f"/api/v1/actions/{ids[0]}/approve")
    assert store.get_db().get_action(ids[0]).state == "approved"


def test_edit_assignee_on_roster(ids):
    r = client.patch(f"/api/v1/actions/{ids[1]}", json={"assignee": "Arya"})
    assert r.status_code == 200
    assert r.json()["action"]["assignee"] == "Arya"
    assert r.json()["action"]["state"] == "pending"


def test_first_name_is_stored_as_the_full_roster_name(ids):
    r = client.patch(f"/api/v1/actions/{ids[1]}", json={"assignee": "nishi"})
    assert r.status_code == 200
    assert r.json()["action"]["assignee"] == "Nishi Kasat"


def test_edit_assignee_not_on_roster_returns_422(ids):
    r = client.patch(f"/api/v1/actions/{ids[1]}", json={"assignee": "Bob"})
    assert r.status_code == 422
    assert "roster" in r.json()["error"]["message"]


def test_edit_unknown_ticket_returns_422(ids):
    assert client.patch(f"/api/v1/actions/{ids[0]}", json={"issue_key": "TEST-77"}).status_code == 422


def test_edit_ticket_key_to_another_open_ticket(ids):
    r = client.patch(f"/api/v1/actions/{ids[0]}", json={"issue_key": "TEST-2", "target_status": "In Review"})
    assert r.status_code == 200
    assert r.json()["action"]["issue_key"] == "TEST-2"
    assert store.get_db().get_action(ids[0]).issue_key == "TEST-2"


def test_edit_transition_to_same_status_returns_422(ids):
    assert client.patch(f"/api/v1/actions/{ids[0]}", json={"target_status": "To Do"}).status_code == 422


def test_edit_after_approval_clears_approval(ids):
    client.post(f"/api/v1/actions/{ids[0]}/approve")
    r = client.patch(f"/api/v1/actions/{ids[0]}", json={"target_status": "In Review"})
    assert r.status_code == 200
    assert r.json()["action"]["target_status"] == "In Review"
    assert r.json()["action"]["state"] == "pending"


def test_changing_only_the_ticket_key_also_clears_approval(ids):
    client.post(f"/api/v1/actions/{ids[0]}/approve")
    r = client.patch(f"/api/v1/actions/{ids[0]}", json={"issue_key": "TEST-2", "target_status": "Done"})
    assert r.json()["action"]["state"] == "pending"


def test_edit_works_after_a_restart(ids):
    store._snapshots.clear()  # the open tickets are read again when needed
    assert client.patch(f"/api/v1/actions/{ids[1]}", json={"assignee": "Arya"}).status_code == 200


def test_edit_rejected_action_returns_409(ids):
    client.post(f"/api/v1/actions/{ids[1]}/reject")
    assert client.patch(f"/api/v1/actions/{ids[1]}", json={"assignee": "Arya"}).status_code == 409


def test_edit_without_changes_returns_400(ids):
    assert client.patch(f"/api/v1/actions/{ids[1]}", json={}).status_code == 400


def test_unknown_action_returns_404_everywhere():
    assert client.post("/api/v1/actions/act_nope/approve").status_code == 404
    assert client.post("/api/v1/actions/act_nope/reject").status_code == 404
    assert client.patch("/api/v1/actions/act_nope", json={"assignee": "Arya"}).status_code == 404
