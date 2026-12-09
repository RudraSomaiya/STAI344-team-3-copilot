"""Arya A3/A4: Teams Graph client + integrations routes (mocked HTTP only)."""
from fastapi.testclient import TestClient

from backend.integrations.teams_client import HttpResponse, TeamsConfig, TeamsGraphClient
from backend.main import app
from backend.services.teams_gateway import set_teams_client
from tests.api_helpers import MEETING, fresh_db, submit  # noqa: F401

client = TestClient(app)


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
        if url.endswith("/me"):
            return HttpResponse(200, {
                "displayName": "Arya Yadav",
                "userPrincipalName": "arya@example.com",
            })
        if url.endswith("/me/joinedTeams"):
            return HttpResponse(200, {"value": [{"id": "team-1", "displayName": "DARN"}]})
        if "/channels/" in url and method == "POST" and url.endswith("/messages"):
            return HttpResponse(201, {"id": "msg-1", "webUrl": "https://teams.example/msg-1"})
        if url.endswith("/channels"):
            return HttpResponse(200, {"value": [{"id": "chan-1", "displayName": "General"}]})
        return HttpResponse(404, {"error": "not found"}, text="not found")


def _connect(monkeypatch):
    monkeypatch.setenv("MS_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("MS_TENANT_ID", "common")
    transport = FakeTransport()
    set_teams_client(TeamsGraphClient(
        TeamsConfig(
            client_id="test-client-id",
            tenant_id="common",
            redirect_uri="http://localhost/cb",
        ),
        http=transport,
    ))
    return transport


def test_integrations_status_disconnected(fresh_db):
    r = client.get("/api/v1/integrations")
    assert r.status_code == 200
    body = r.json()
    providers = {i["provider"]: i for i in body["integrations"]}
    assert providers["microsoft"]["connected"] is False
    assert providers["wispr_flow"]["connected"] is False
    assert body["project_channels"] == []


def test_teams_connect_and_callback_stores_account(fresh_db, monkeypatch):
    _connect(monkeypatch)
    connect = client.get("/api/v1/integrations/teams/connect")
    assert connect.status_code == 200
    url = connect.json()["authorize_url"]
    assert "login.microsoftonline.com" in url
    assert "test-client-id" in url
    assert "state=" in url
    # Extract state from authorize URL.
    state = url.split("state=")[1].split("&")[0]
    r = client.get(
        "/api/v1/integrations/teams/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert r.status_code in (302, 307)
    status = client.get("/api/v1/integrations").json()
    teams = next(i for i in status["integrations"] if i["provider"] == "microsoft")
    assert teams["connected"] is True
    assert teams["connected_account"] == "arya@example.com"


def test_callback_rejects_bad_state(fresh_db, monkeypatch):
    _connect(monkeypatch)
    r = client.get(
        "/api/v1/integrations/teams/callback",
        params={"code": "auth-code", "state": "not-issued"},
        follow_redirects=False,
    )
    assert r.status_code == 400


def test_list_teams_and_channels(fresh_db, monkeypatch):
    _connect(monkeypatch)
    state = client.get("/api/v1/integrations/teams/connect").json()["authorize_url"].split("state=")[1].split("&")[0]
    client.get("/api/v1/integrations/teams/callback", params={"code": "auth-code", "state": state}, follow_redirects=False)
    teams = client.get("/api/v1/teams/teams")
    assert teams.status_code == 200
    assert teams.json() == [{"id": "team-1", "displayName": "DARN"}]
    channels = client.get("/api/v1/teams/team-1/channels")
    assert channels.status_code == 200
    assert channels.json()[0]["id"] == "chan-1"


def test_save_default_channel_and_post_uses_transcript(fresh_db, monkeypatch):
    transport = _connect(monkeypatch)
    state = client.get("/api/v1/integrations/teams/connect").json()["authorize_url"].split("state=")[1].split("&")[0]
    client.get("/api/v1/integrations/teams/callback", params={"code": "auth-code", "state": state}, follow_redirects=False)
    put = client.put("/api/v1/projects/TEST/teams-channel", json={
        "team_id": "team-1", "channel_id": "chan-1",
        "team_name": "DARN", "channel_name": "General",
    })
    assert put.status_code == 200

    meeting_id = submit(client)
    first = client.post(f"/api/v1/meetings/{meeting_id}/teams-post", json={})
    assert first.status_code == 200
    assert first.json()["web_url"] == "https://teams.example/msg-1"
    assert first.json()["replayed"] is False
    posts = [c for c in transport.calls if c["method"] == "POST" and str(c["url"]).endswith("/messages")]
    assert len(posts) == 1
    assert MEETING["transcript"] in posts[0]["json"]["body"]["content"]

    second = client.post(f"/api/v1/meetings/{meeting_id}/teams-post", json={})
    assert second.status_code == 200
    assert second.json()["replayed"] is True
    posts_after = [c for c in transport.calls if c["method"] == "POST" and str(c["url"]).endswith("/messages")]
    assert len(posts_after) == 1

    listed = client.get(f"/api/v1/meetings/{meeting_id}/teams-post")
    assert listed.status_code == 200
    assert listed.json()[0]["web_url"] == "https://teams.example/msg-1"
    detail = client.get(f"/api/v1/meetings/{meeting_id}").json()
    assert detail["teams_posts"][0]["web_url"] == "https://teams.example/msg-1"


def test_disconnect_teams(fresh_db, monkeypatch):
    _connect(monkeypatch)
    state = client.get("/api/v1/integrations/teams/connect").json()["authorize_url"].split("state=")[1].split("&")[0]
    client.get("/api/v1/integrations/teams/callback", params={"code": "auth-code", "state": state}, follow_redirects=False)
    r = client.delete("/api/v1/integrations/teams")
    assert r.status_code == 200
    assert r.json()["connected"] is False
    assert client.get("/api/v1/teams/teams").status_code == 401


def test_expired_token_is_refreshed(fresh_db, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from backend import store
    from backend.services.teams_gateway import TEAMS_SERVICE, load_access_token, get_teams_client

    transport = _connect(monkeypatch)
    state = client.get("/api/v1/integrations/teams/connect").json()["authorize_url"].split("state=")[1].split("&")[0]
    client.get(
        "/api/v1/integrations/teams/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    # Force an expired token blob so the next load refreshes.
    store.get_db().save_integration_connection(
        TEAMS_SERVICE,
        connected_account="arya@example.com",
        tokens={
            "access_token": "old-access",
            "refresh_token": "refresh-abc",
            "expires_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
        },
        expires_at=(datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
    )
    token = load_access_token(get_teams_client())
    assert token == "access-abc"
    assert any(str(c["url"]).endswith("/token") for c in transport.calls)


def test_timeout_maps_to_504():
    from backend.integrations.teams_client import TeamsClientError
    from backend.services.teams_gateway import map_teams_error

    exc = TeamsClientError("Teams request timed out", status_code=504, safe_code="TEAMS_TIMEOUT")
    mapped = map_teams_error(exc)
    assert mapped.status_code == 504
    assert mapped.detail["code"] == "TEAMS_TIMEOUT"


def test_format_minutes_unchanged_fields():
    text = TeamsGraphClient.format_minutes(
        "Standup", "standup", "2026-12-07", "We shipped the API."
    )
    assert "Standup" in text
    assert "We shipped the API." in text
