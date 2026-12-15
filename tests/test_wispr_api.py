"""Offline FastAPI Route Tests for Wispr Flow Endpoints & Re-Import Flagging (PM-138).

Covers PRD §9.3, §11.1, §14, and Task D4:
- GET /api/v1/wispr/status
- POST /api/v1/wispr/connect, GET /api/v1/wispr/callback, POST /api/v1/wispr/disconnect
- GET /api/v1/wispr/notes (disconnected 401 behavior without breaking manual meetings, recent notes, Cloud Sync hint)
- GET /api/v1/wispr/notes/{note_id} (prefill payload, empty & >15,000-char rejection, duplicate source_note_id flagging)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import store
from backend.integrations.wispr_client import (
    EMPTY_NOTEBOOK_HINT,
    WisprConfig,
    WisprMcpClient,
    WisprTimeoutError,
    WisprUnavailableError,
)
from backend.main import app
from backend.routes.wispr import get_wispr_client
from tests.api_helpers import MEETING, fresh_db  # noqa: F401

pytestmark = pytest.mark.usefixtures("fresh_db")
client = TestClient(app)


class StubWisprTransport:
    """Offline programmable Wispr MCP transport for FastAPI route tests."""

    def __init__(self, handler=None) -> None:
        self.handler = handler
        self.calls: List[tuple[str, Dict[str, Any]]] = []

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        self.calls.append((name, arguments))
        if self.handler is not None:
            return self.handler(name, arguments)
        return {"notes": []}


@pytest.fixture
def override_wispr():
    transport_holder: Dict[str, Any] = {"transport": StubWisprTransport()}

    def _provider() -> WisprMcpClient:
        return WisprMcpClient(
            config=WisprConfig(),
            db=store.get_db(),
            transport=transport_holder["transport"],
        )

    app.dependency_overrides[get_wispr_client] = _provider
    try:
        yield transport_holder
    finally:
        app.dependency_overrides.pop(get_wispr_client, None)


def test_wispr_status_disconnected_then_connected_never_exposes_tokens(override_wispr):
    res1 = client.get("/api/v1/wispr/status")
    assert res1.status_code == 200
    assert res1.json()["connected"] is False

    secret_token = "wispr-secret-token-should-not-leak"
    override_wispr_client = WisprMcpClient(config=WisprConfig(), db=store.get_db())
    override_wispr_client.save_tokens(
        {"access_token": secret_token, "refresh_token": "refresh-secret", "expires_in": 3600},
        connected_account="dakshya@example.edu",
    )

    res2 = client.get("/api/v1/wispr/status")
    assert res2.status_code == 200
    body = res2.json()
    assert body["connected"] is True
    assert body["connected_account"] == "dakshya@example.edu"
    assert secret_token not in res2.text
    assert "refresh-secret" not in res2.text


def test_wispr_connect_callback_and_disconnect_lifecycle(monkeypatch: pytest.MonkeyPatch):
    def oauth_http_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/.well-known/oauth-protected-resource/connect/mcp") or url.endswith(
            "/.well-known/oauth-protected-resource"
        ):
            return httpx.Response(
                200,
                json={
                    "resource": "https://api.wisprflow.ai/connect/mcp",
                    "authorization_servers": ["https://auth.wisprflow.ai"],
                },
            )
        if url == "https://auth.wisprflow.ai/.well-known/oauth-authorization-server":
            return httpx.Response(
                200,
                json={
                    "issuer": "https://auth.wisprflow.ai",
                    "authorization_endpoint": "https://auth.wisprflow.ai/authorize",
                    "token_endpoint": "https://auth.wisprflow.ai/token",
                    "registration_endpoint": "https://auth.wisprflow.ai/register",
                    "response_types_supported": ["code"],
                    "code_challenge_methods_supported": ["S256"],
                },
            )
        if url == "https://auth.wisprflow.ai/register":
            return httpx.Response(
                201,
                json={
                    "client_id": "route-test-client",
                    "redirect_uris": ["http://127.0.0.1:8000/api/v1/wispr/callback"],
                },
            )
        if url == "https://auth.wisprflow.ai/token":
            return httpx.Response(
                200,
                json={
                    "access_token": "oauth-route-access",
                    "refresh_token": "oauth-route-refresh",
                    "expires_in": 3600,
                    "account": "notes@team.edu",
                },
            )
        return httpx.Response(404)

    mock_http_client = httpx.AsyncClient(transport=httpx.MockTransport(oauth_http_handler))
    real_client = WisprMcpClient(config=WisprConfig(), db=store.get_db())
    orig_start = real_client.start_oauth_flow
    orig_complete = real_client.complete_oauth_flow

    async def fake_start_oauth_flow(redirect_uri: Optional[str] = None):
        return await orig_start(
            redirect_uri=redirect_uri, http_client=mock_http_client
        )

    async def fake_complete_oauth_flow(code: str, state: str):
        return await orig_complete(
            code=code, state=state, http_client=mock_http_client
        )

    monkeypatch.setattr(real_client, "start_oauth_flow", fake_start_oauth_flow)
    monkeypatch.setattr(real_client, "complete_oauth_flow", fake_complete_oauth_flow)
    app.dependency_overrides[get_wispr_client] = lambda: real_client

    try:
        conn_resp = client.post("/api/v1/wispr/connect")
        assert conn_resp.status_code == 200
        state = conn_resp.json()["state"]
        auth_url = urlparse(conn_resp.json()["authorization_url"])
        assert parse_qs(auth_url.query)["code_challenge_method"] == ["S256"]

        bad_cb = client.get("/api/v1/wispr/callback", params={"code": "c1", "state": "bad"})
        assert bad_cb.status_code == 422
        assert bad_cb.json()["error"]["code"] == "WISPR_VALIDATION_ERROR"

        declined_cb = client.get(
            "/api/v1/wispr/callback",
            params={"error": "access_denied", "error_description": "User cancelled"},
        )
        assert declined_cb.status_code == 400
        assert declined_cb.json()["error"]["code"] == "WISPR_OAUTH_ERROR"

        ok_cb = client.get("/api/v1/wispr/callback", params={"code": "ok-code", "state": state})
        assert ok_cb.status_code == 200
        assert ok_cb.json()["connected"] is True
        assert ok_cb.json()["connected_account"] == "notes@team.edu"

        disc = client.post("/api/v1/wispr/disconnect")
        assert disc.status_code == 200
        assert disc.json()["disconnected"] is True

        disc_again = client.post("/api/v1/wispr/disconnect")
        assert disc_again.status_code == 200
        assert disc_again.json()["disconnected"] is False
    finally:
        app.dependency_overrides.pop(get_wispr_client, None)


def test_list_notes_when_disconnected_returns_401_without_blocking_manual_mode(override_wispr):
    res = client.get("/api/v1/wispr/notes")
    assert res.status_code == 401
    err = res.json()["error"]
    assert err["code"] == "WISPR_NOT_CONNECTED"
    assert "request_id" in err
    assert res.headers.get("X-Request-ID") == err["request_id"]

    # Manual paste/upload flow continues working normally
    manual = client.post("/api/v1/meetings", json=MEETING)
    assert manual.status_code == 202


def test_list_notes_and_empty_cloud_sync_hint(override_wispr):
    WisprMcpClient(db=store.get_db()).save_tokens({"access_token": "tok-1", "expires_in": 3600})

    # Empty notebook case shows Cloud Sync hint
    override_wispr["transport"] = StubWisprTransport(handler=lambda _n, _a: {"notes": []})
    empty_res = client.get("/api/v1/wispr/notes")
    assert empty_res.status_code == 200
    assert empty_res.json()["notes"] == []
    assert empty_res.json()["empty_hint"] == EMPTY_NOTEBOOK_HINT

    # Non-empty list includes dropdown fields
    override_wispr["transport"] = StubWisprTransport(
        handler=lambda _n, _a: {
            "notes": [
                {
                    "id": "wn-1",
                    "title": "Sprint 5 Planning",
                    "date": "2026-12-07T10:00:00Z",
                    "duration_seconds": 1800,
                }
            ]
        }
    )
    list_res = client.get("/api/v1/wispr/notes")
    assert list_res.status_code == 200
    item = list_res.json()["notes"][0]
    assert item == {
        "note_id": "wn-1",
        "title": "Sprint 5 Planning",
        "date": "2026-12-07",
        "duration": "30 min",
        "duration_seconds": 1800,
        "already_imported": False,
        "already_imported_meeting_id": None,
    }


def test_get_note_detail_prefills_and_flags_reimport(override_wispr):
    db = store.get_db()
    WisprMcpClient(db=db).save_tokens({"access_token": "tok-1", "expires_in": 3600})

    def mcp_handler(name: str, args: Dict[str, Any]):
        if "list" in name:
            return {
                "notes": [
                    {"id": "note-99", "title": "Weekly Sync", "date": "2026-12-07", "duration": "20 min"}
                ]
            }
        return {
            "note": {
                "note_id": args.get("meeting_id") or args.get("note_id") or "note-99",
                "title": "Weekly Sync",
                "date": "2026-12-07",
                "summary": "Nishi will update the New Analysis dropdown.",
                "duration": "20 min",
            }
        }

    override_wispr["transport"] = StubWisprTransport(handler=mcp_handler)

    first = client.get("/api/v1/wispr/notes/note-99")
    assert first.status_code == 200
    assert first.json()["already_imported"] is False
    assert first.json()["already_imported_meeting_id"] is None
    assert first.json()["reimport_warning"] is None
    assert first.json()["summary"] == "Nishi will update the New Analysis dropdown."

    # Simulate an existing meeting imported from note-99 in SQLite
    existing = db.create_meeting(
        title="Weekly Sync",
        meeting_date="2026-12-07",
        project_key="TEST",
        transcript="Nishi will update the New Analysis dropdown.",
        source="wispr_flow",
        source_note_id="note-99",
    )

    relist = client.get("/api/v1/wispr/notes")
    assert relist.status_code == 200
    assert relist.json()["notes"][0]["already_imported"] is True
    assert relist.json()["notes"][0]["already_imported_meeting_id"] == existing.id

    second = client.get("/api/v1/wispr/notes/note-99")
    assert second.status_code == 200
    body = second.json()
    assert body["already_imported"] is True
    assert body["already_imported_meeting_id"] == existing.id
    assert existing.id in body["reimport_warning"]


def test_get_note_rejects_empty_and_over_15k_char_notes_with_prd_error(override_wispr):
    WisprMcpClient(db=store.get_db()).save_tokens({"access_token": "tok-1", "expires_in": 3600})

    # Empty note summary -> 422 VALIDATION_ERROR
    override_wispr["transport"] = StubWisprTransport(
        handler=lambda _n, _a: {"note_id": "n-empty", "title": "Empty Note", "summary": "   "}
    )
    empty_res = client.get("/api/v1/wispr/notes/n-empty")
    assert empty_res.status_code == 422
    assert empty_res.json()["error"]["code"] == "VALIDATION_ERROR"

    # >15,000 character note summary -> 422 VALIDATION_ERROR
    override_wispr["transport"] = StubWisprTransport(
        handler=lambda _n, _a: {
            "note_id": "n-long",
            "title": "Long Note",
            "summary": "x" * 15001,
        }
    )
    long_res = client.get("/api/v1/wispr/notes/n-long")
    assert long_res.status_code == 422
    err = long_res.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert "15000" in err["message"]


def test_wispr_timeout_outage_and_missing_note_return_prd_errors(override_wispr):
    WisprMcpClient(db=store.get_db()).save_tokens({"access_token": "tok-1", "expires_in": 3600})

    def raise_timeout(_n, _a):
        raise WisprTimeoutError()

    def raise_unavailable(_n, _a):
        raise WisprUnavailableError()

    def raise_not_found(_n, _a):
        return FakeNotFoundResult()

    class FakeNotFoundResult:
        isError = True
        content = [{"text": "404 note not found"}]

    override_wispr["transport"] = StubWisprTransport(handler=raise_timeout)
    r_timeout = client.get("/api/v1/wispr/notes")
    assert r_timeout.status_code == 504
    assert r_timeout.json()["error"]["code"] == "WISPR_TIMEOUT"

    override_wispr["transport"] = StubWisprTransport(handler=raise_unavailable)
    r_unavail = client.get("/api/v1/wispr/notes")
    assert r_unavail.status_code == 503
    assert r_unavail.json()["error"]["code"] == "WISPR_UNAVAILABLE"

    override_wispr["transport"] = StubWisprTransport(handler=raise_not_found)
    r_missing = client.get("/api/v1/wispr/notes/unknown-id")
    assert r_missing.status_code == 404
    assert r_missing.json()["error"]["code"] == "WISPR_NOTE_NOT_FOUND"


def test_wispr_callback_redirects_browser_without_leaking_tokens(override_wispr):
    async def ok_complete(code: str, state: str):
        return WisprMcpClient(db=store.get_db()).save_tokens(
            {"access_token": "tok-secret-123", "expires_in": 3600}
        )

    stub_client = WisprMcpClient(db=store.get_db(), transport=override_wispr["transport"])
    stub_client.complete_oauth_flow = ok_complete
    app.dependency_overrides[get_wispr_client] = lambda: stub_client
    try:
        res = client.get(
            "/api/v1/wispr/callback",
            params={"code": "auth-code", "state": "state-1"},
            headers={"Accept": "text/html,application/xhtml+xml"},
            follow_redirects=False,
        )
        assert res.status_code in (302, 307)
        location = res.headers["location"]
        assert location.endswith("/settings?wispr=connected")
        assert "tok-secret-123" not in location
        assert "auth-code" not in location
    finally:
        app.dependency_overrides.pop(get_wispr_client, None)
