"""Arya A3/A4: Teams Graph client + integrations routes (mocked HTTP only)."""
from typing import Any, Dict, Optional

import pytest
from fastapi.testclient import TestClient

from backend.integrations.teams_client import HttpResponse, TeamsConfig, TeamsGraphClient
from backend.main import app
from backend.services.teams_gateway import set_teams_client
from tests.api_helpers import MEETING, fresh_db, submit  # noqa: F401

client = TestClient(app)
pytestmark = pytest.mark.usefixtures("fresh_db")


class FakeTransport:
    def __init__(self):
        self.calls = []

    def request(self, method, url, *, headers=None, json=None, data=None, params=None, timeout=30.0) -> HttpResponse:
        self.calls.append({"method": method, "url": url, "json": json, "data": data})
        if url.endswith("/oauth2/v2.0/token"):
            return HttpResponse(200, {
                "access_token": "access-abc",
                "refresh_token": "refresh-abc",
                "expires_in": 3600,
            })
        if url.endswith("/me/joinedTeams"):
            return HttpResponse(200, {"value": [{"id": "team-1", "displayName": "DARN"}]})
        if "/channels/" in url and method == "POST" and url.endswith("/messages"):
            return HttpResponse(201, {"id": "msg-1", "webUrl": "https://teams.example/msg-1"})
        if url.endswith("/channels"):
            return HttpResponse(200, {"value": [{"id": "chan-1", "displayName": "General"}]})
        return HttpResponse(404, {"error": "not found"}, text="not found")


@pytest.fixture
def teams_ready(monkeypatch):
    monkeypatch.setenv("MS_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("MS_TENANT_ID", "common")
    transport = FakeTransport()
    set_teams_client(TeamsGraphClient(
        TeamsConfig(client_id="test-client-id", tenant_id="common", redirect_uri="http://localhost/cb"),
        http=transport,
    ))
    return transport


def test_integrations_status_disconnected():
    r = client.get("/api/v1/integrations")
    assert r.status_code == 200
    body = r.json()
    providers = {i["provider"]: i for i in body["integrations"]}
    assert providers["teams"]["connected"] is False
    assert providers["wispr_flow"]["connected"] is False
    assert body["project_channels"] == []


def test_teams_connect_returns_authorize_url(teams_ready):
    r = client.get("/api/v1/integrations/teams/connect")
    assert r.status_code == 200
    assert "login.microsoftonline.com" in r.json()["authorize_url"]
    assert "test-client-id" in r.json()["authorize_url"]


def test_teams_callback_stores_encrypted_token(teams_ready):
    r = client.get("/api/v1/integrations/teams/callback", params={"code": "auth-code"}, follow_redirects=False)
    assert r.status_code in (302, 307)
    status = client.get("/api/v1/integrations").json()
    teams = next(i for i in status["integrations"] if i["provider"] == "teams")
    assert teams["connected"] is True


def test_list_teams_and_channels(teams_ready):
    client.get("/api/v1/integrations/teams/callback", params={"code": "auth-code"}, follow_redirects=False)
    teams = client.get("/api/v1/teams/teams")
    assert teams.status_code == 200
    assert teams.json() == [{"id": "team-1", "displayName": "DARN"}]
    channels = client.get("/api/v1/teams/team-1/channels")
    assert channels.status_code == 200
    assert channels.json()[0]["id"] == "chan-1"


def test_save_default_channel_and_post_idempotent(teams_ready):
    client.get("/api/v1/integrations/teams/callback", params={"code": "auth-code"}, follow_redirects=False)
    put = client.put("/api/v1/projects/TEST/teams-channel", json={
        "team_id": "team-1", "channel_id": "chan-1",
        "team_name": "DARN", "channel_name": "General",
    })
    assert put.status_code == 200

    meeting_id = submit(client)
    first = client.post(f"/api/v1/meetings/{meeting_id}/teams-post", json={"summary": "Standup notes"})
    assert first.status_code == 200
    assert first.json()["web_url"] == "https://teams.example/msg-1"
    assert first.json()["replayed"] is False

    second = client.post(f"/api/v1/meetings/{meeting_id}/teams-post", json={})
    assert second.status_code == 200
    assert second.json()["web_url"] == first.json()["web_url"]
    assert second.json()["replayed"] is True
    # Only one Graph message POST should have happened.
    posts = [c for c in teams_ready.calls if c["method"] == "POST" and str(c["url"]).endswith("/messages")]
    assert len(posts) == 1


def test_teams_post_works_when_jira_actions_were_rejected(teams_ready):
    client.get("/api/v1/integrations/teams/callback", params={"code": "auth-code"}, follow_redirects=False)
    client.put("/api/v1/projects/TEST/teams-channel", json={"team_id": "team-1", "channel_id": "chan-1"})
    # Mock AI always creates one rejected problem action; posting must still succeed.
    meeting_id = submit(client)
    r = client.post(f"/api/v1/meetings/{meeting_id}/teams-post", json={"summary": "Minutes"})
    assert r.status_code == 200
    assert r.json()["web_url"]


def test_disconnect_teams(teams_ready):
    client.get("/api/v1/integrations/teams/callback", params={"code": "auth-code"}, follow_redirects=False)
    r = client.delete("/api/v1/integrations/teams")
    assert r.status_code == 200
    assert r.json()["connected"] is False
    assert client.get("/api/v1/teams/teams").status_code == 401


def test_format_minutes_unchanged_fields():
    text = TeamsGraphClient.format_minutes("Standup", "standup", "2026-12-07", "We shipped the API.")
    assert "Standup" in text
    assert "standup" in text
    assert "2026-12-07" in text
    assert "We shipped the API." in text
