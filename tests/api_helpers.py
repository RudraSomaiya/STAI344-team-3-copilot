"""Shared helpers for the API tests. Every test gets its own empty SQLite file, so the
real data/darn.db is never touched."""
import pytest
from cryptography.fernet import Fernet

from backend import rules, store
from backend.jira.config import JiraConfig

MEETING = {
    "title": "Standup",
    "meeting_date": "2026-11-20",
    "project_key": "TEST",
    "transcript": "I started the API endpoint design this morning. Nishi will build the review screen.",
}
# The mock AI turns MEETING into: a transition on TEST-1, a new ticket, and one action that
# the checks drop (it names TEST-99, which does not exist).


@pytest.fixture
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DARN_DB_PATH", str(tmp_path / "copilot.db"))
    # PM-135 crypto requires a real Fernet key.
    monkeypatch.setenv("DARN_TOKEN_KEY", Fernet.generate_key().decode("ascii"))
    monkeypatch.delenv("AI_MODE", raising=False)
    monkeypatch.delenv("JIRA_MODE", raising=False)
    # Never read the developer's real .env: roster and allowlist are the built-in defaults.
    monkeypatch.setattr(rules, "get_config", lambda: JiraConfig())
    store._snapshots.clear()
    # Reset any Teams client / OAuth state injected by earlier tests.
    from backend.services import teams_gateway
    teams_gateway.set_teams_client(None)
    teams_gateway.clear_oauth_states()


def submit(client, **overrides) -> str:
    """Submit a meeting and return its id."""
    response = client.post("/api/v1/meetings", json={**MEETING, **overrides})
    assert response.status_code == 202, response.text
    return response.json()["meeting_id"]


def detail(client, meeting_id: str) -> dict:
    return client.get(f"/api/v1/meetings/{meeting_id}").json()


def actions_by_type(client, meeting_id: str) -> dict:
    return {a["type"]: a for a in detail(client, meeting_id)["actions"]}
