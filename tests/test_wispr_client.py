"""Offline Unit Tests for Wispr Flow Remote MCP Client Wrapper (PM-137).

Covers PRD §9.1, §9.2, §11.1, §12, and §16:
- Encrypted SQLite token persistence & revocation via Task D1 (`integrations` table)
- OAuth 2.0 + PKCE discovery, registration, callback exchange, and refresh
- Strictly read-only Notetaker enforcement (no dictations, no mutations)
- Single-module tool discovery & payload normalization
- Empty notebook Cloud Sync hint, timeouts, auth expiry, and unreachable errors
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from backend.db.connection import get_db_connection, init_db
from backend.db.repository import DarnDatabase
from backend.integrations.wispr_client import (
    EMPTY_NOTEBOOK_HINT,
    WISPR_SERVICE_NAME,
    WisprAuthExpiredError,
    WisprConfig,
    WisprMcpClient,
    WisprNotConnectedError,
    WisprNoteNotFoundError,
    WisprPolicyError,
    WisprTimeoutError,
    WisprUnavailableError,
    WisprValidationError,
)


@dataclass
class FakeTextContent:
    text: str


@dataclass
class FakeCallToolResult:
    content: List[FakeTextContent]
    isError: bool = False
    structuredContent: Optional[Dict[str, Any]] = None


class FakeWisprTransport:
    """In-memory programmable Wispr MCP transport with optional tool discovery."""

    def __init__(
        self,
        *,
        tools: Optional[List[Dict[str, Any]]] = None,
        handler=None,
    ) -> None:
        self.tools = tools
        self.handler = handler
        self.calls: List[tuple[str, Dict[str, Any]]] = []

    async def list_tools(self) -> Any:
        if self.tools is None:
            raise AttributeError("list_tools not supported")
        return {"tools": self.tools}

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        self.calls.append((name, arguments))
        if self.handler is not None:
            result = self.handler(name, arguments)
            if asyncio.iscoroutine(result):
                return await result
            return result
        return {"notes": []}


@pytest.fixture
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> DarnDatabase:
    db_file = tmp_path / "wispr_test.db"
    monkeypatch.setenv("DARN_DB_PATH", str(db_file))
    init_db(db_file)
    return DarnDatabase(db_file)


def test_config_strips_trailing_slash_from_mcp_url(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("WISPR_MCP_URL", "https://api.wisprflow.ai/connect/mcp/")
    cfg = WisprConfig.from_env()
    assert cfg.mcp_url == "https://api.wisprflow.ai/connect/mcp"


@pytest.mark.asyncio
async def test_disconnected_status_and_raises_not_connected(isolated_db: DarnDatabase):
    client = WisprMcpClient(config=WisprConfig(), db=isolated_db, transport=FakeWisprTransport())
    status = client.get_status()
    assert status.connected is False
    assert status.needs_reauth is False

    with pytest.raises(WisprNotConnectedError):
        await client.list_recent_notes()

    with pytest.raises(WisprNotConnectedError):
        await client.get_note("note-123")


def test_save_tokens_encrypted_in_sqlite_and_disconnect(isolated_db: DarnDatabase):
    client = WisprMcpClient(config=WisprConfig(), db=isolated_db, transport=FakeWisprTransport())
    secret_access = "wispr-secret-access-token-999"
    secret_refresh = "wispr-secret-refresh-token-888"

    client.save_tokens(
        {"access_token": secret_access, "refresh_token": secret_refresh, "expires_in": 3600},
        connected_account="dakshya@example.edu",
    )

    status = client.get_status()
    assert status.connected is True
    assert status.connected_account == "dakshya@example.edu"
    assert status.needs_reauth is False

    # Verify raw SQLite column does not store plaintext tokens
    with get_db_connection(isolated_db.db_path) as conn:
        row = conn.execute(
            "SELECT encrypted_tokens FROM integrations WHERE service = ?",
            (WISPR_SERVICE_NAME,),
        ).fetchone()
    assert row is not None
    assert secret_access not in row["encrypted_tokens"]
    assert secret_refresh not in row["encrypted_tokens"]

    assert client.disconnect() is True
    assert client.get_status().connected is False
    assert client.disconnect() is False


@pytest.mark.asyncio
async def test_list_recent_notes_normalizes_mcp_payload_and_respects_limit(isolated_db: DarnDatabase):
    tools_meta = [
        {"name": "list_dictations", "inputSchema": {"properties": {"limit": {"type": "integer"}}}},
        {
            "name": "list_recent_meetings",
            "inputSchema": {"properties": {"max_results": {"type": "integer"}}},
        },
        {
            "name": "get_meeting_summary",
            "inputSchema": {"properties": {"meeting_id": {"type": "string"}}},
        },
    ]

    def handler(name: str, args: Dict[str, Any]):
        assert name == "list_recent_meetings"
        assert args == {"max_results": 2}
        payload = {
            "meetings": [
                {
                    "id": "m-1",
                    "title": "Sprint 4 Standup",
                    "started_at": "2026-12-07T09:15:00Z",
                    "duration_seconds": 900,
                },
                {
                    "note_id": "m-2",
                    "name": "Architecture Sync",
                    "meeting_date": "2026-12-06",
                    "duration": "25 min",
                },
                {
                    "meeting_id": "m-3",
                    "title": "Extra Beyond Limit",
                    "date": "2026-12-05",
                },
            ]
        }
        return FakeCallToolResult(content=[FakeTextContent(text=json.dumps(payload))])

    transport = FakeWisprTransport(tools=tools_meta, handler=handler)
    client = WisprMcpClient(config=WisprConfig(), db=isolated_db, transport=transport)
    client.save_tokens({"access_token": "tok-ok", "expires_in": 3600})

    result = await client.list_recent_notes(limit=2)
    assert result.empty_hint is None
    assert len(result.notes) == 2
    assert result.notes[0].note_id == "m-1"
    assert result.notes[0].title == "Sprint 4 Standup"
    assert result.notes[0].date == "2026-12-07"
    assert result.notes[0].duration == "15 min"
    assert result.notes[0].duration_seconds == 900
    assert result.notes[1].note_id == "m-2"
    assert result.notes[1].title == "Architecture Sync"
    assert result.notes[1].duration == "25 min"


@pytest.mark.asyncio
async def test_list_recent_notes_empty_returns_cloud_sync_hint(isolated_db: DarnDatabase):
    transport = FakeWisprTransport(handler=lambda _name, _args: {"notes": []})
    client = WisprMcpClient(config=WisprConfig(), db=isolated_db, transport=transport)
    client.save_tokens({"access_token": "tok-ok", "expires_in": 3600})

    result = await client.list_recent_notes()
    assert result.notes == []
    assert result.empty_hint == EMPTY_NOTEBOOK_HINT
    assert "Notetaker" in result.empty_hint
    assert "Cloud Sync" in result.empty_hint


@pytest.mark.asyncio
async def test_get_note_fetches_single_chosen_note_with_discovered_arg_key(isolated_db: DarnDatabase):
    tools_meta = [
        {
            "name": "get_meeting_note",
            "inputSchema": {"properties": {"note_id": {"type": "string"}}},
        }
    ]

    def handler(name: str, args: Dict[str, Any]):
        assert name == "get_meeting_note"
        assert args == {"note_id": "note-42"}
        return FakeCallToolResult(
            content=[],
            structuredContent={
                "note": {
                    "note_id": "note-42",
                    "title": "PM Sync",
                    "created_at": "2026-12-07T11:00:00Z",
                    "summary": "Dakshya finishes PM-137 today. Rudra checks prompt v5.",
                    "duration_minutes": 18,
                }
            },
        )

    transport = FakeWisprTransport(tools=tools_meta, handler=handler)
    client = WisprMcpClient(config=WisprConfig(), db=isolated_db, transport=transport)
    client.save_tokens({"access_token": "tok-ok", "expires_in": 3600})

    detail = await client.get_note("note-42")
    assert detail.note_id == "note-42"
    assert detail.title == "PM Sync"
    assert detail.date == "2026-12-07"
    assert detail.summary == "Dakshya finishes PM-137 today. Rudra checks prompt v5."
    assert detail.duration == "18 min"
    assert detail.duration_seconds == 1080


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "forbidden_tool",
    ["list_dictations", "get_dictation_history", "delete_note", "update_meeting", "create_note"],
)
async def test_strict_read_only_blocks_dictation_and_mutation_tools(
    isolated_db: DarnDatabase, forbidden_tool: str
):
    transport = FakeWisprTransport()
    cfg = WisprConfig(list_notes_tool=forbidden_tool, get_note_tool=forbidden_tool)
    client = WisprMcpClient(config=cfg, db=isolated_db, transport=transport)
    client.save_tokens({"access_token": "tok-ok", "expires_in": 3600})

    with pytest.raises(WisprPolicyError):
        await client.list_recent_notes()

    with pytest.raises(WisprPolicyError):
        await client.get_note("n-1")

    assert transport.calls == []


@pytest.mark.asyncio
async def test_oauth_pkce_flow_start_and_complete_with_mock_http(isolated_db: DarnDatabase):
    captured_token_body: Dict[str, str] = {}

    def mock_oauth_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/.well-known/oauth-protected-resource/connect/mcp") or (
            url.endswith("/.well-known/oauth-protected-resource")
        ):
            return httpx.Response(
                200,
                json={
                    "resource": "https://api.wisprflow.ai/connect/mcp",
                    "authorization_servers": ["https://auth.wisprflow.ai"],
                    "scopes_supported": ["notes:read", "offline_access"],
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
                    "grant_types_supported": ["authorization_code", "refresh_token"],
                    "code_challenge_methods_supported": ["S256"],
                },
            )
        if url == "https://auth.wisprflow.ai/register":
            return httpx.Response(
                201,
                json={
                    "client_id": "dyn-client-123",
                    "client_secret": "dyn-secret-xyz",
                    "redirect_uris": ["http://127.0.0.1:8000/api/v1/wispr/callback"],
                },
            )
        if url == "https://auth.wisprflow.ai/token":
            parsed_body = parse_qs(request.content.decode("utf-8"))
            captured_token_body.update({k: v[0] for k, v in parsed_body.items()})
            return httpx.Response(
                200,
                json={
                    "access_token": "fresh-wispr-access",
                    "refresh_token": "fresh-wispr-refresh",
                    "token_type": "Bearer",
                    "expires_in": 3600,
                    "scope": "notes:read offline_access",
                    "account": "arya@university.edu",
                },
            )
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(mock_oauth_handler)) as mock_http:
        client = WisprMcpClient(config=WisprConfig(), db=isolated_db)
        start = await client.start_oauth_flow(http_client=mock_http)

        auth_url = urlparse(start["authorization_url"])
        qs = parse_qs(auth_url.query)
        assert auth_url.netloc == "auth.wisprflow.ai"
        assert qs["client_id"] == ["dyn-client-123"]
        assert qs["code_challenge_method"] == ["S256"]
        assert qs["state"] == [start["state"]]
        assert client.get_status().connected is False  # Not connected until callback finishes

        with pytest.raises(WisprValidationError):
            await client.complete_oauth_flow(code="abc", state="wrong-state", http_client=mock_http)

        status = await client.complete_oauth_flow(
            code="auth-code-777",
            state=start["state"],
            http_client=mock_http,
        )

    assert status.connected is True
    assert status.connected_account == "arya@university.edu"
    assert captured_token_body["grant_type"] == "authorization_code"
    assert captured_token_body["code"] == "auth-code-777"
    assert len(captured_token_body["code_verifier"]) >= 43

    stored = isolated_db.get_integration_tokens(WISPR_SERVICE_NAME)
    assert stored is not None
    assert stored["access_token"] == "fresh-wispr-access"
    assert stored["refresh_token"] == "fresh-wispr-refresh"
    assert "pending_oauth" not in stored


@pytest.mark.asyncio
async def test_expired_token_triggers_refresh_or_marks_auth_expired(
    isolated_db: DarnDatabase, monkeypatch: pytest.MonkeyPatch
):
    past_iso = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    client = WisprMcpClient(
        config=WisprConfig(),
        db=isolated_db,
        transport=FakeWisprTransport(handler=lambda _n, _a: {"notes": [{"id": "n-9", "title": "Refreshed Note"}]}),
    )
    client.save_tokens(
        {
            "access_token": "expired-token",
            "refresh_token": "valid-refresh-token",
            "oauth_metadata": {"token_endpoint": "https://auth.wisprflow.ai/token"},
            "client_info": {"client_id": "cid-1"},
        },
        connected_account="user@team.edu",
        expires_at=past_iso,
    )

    called_refresh = {"count": 0}

    async def fake_refresh(**_kwargs):
        called_refresh["count"] += 1
        updated = {
            "access_token": "renewed-token",
            "refresh_token": "valid-refresh-token",
            "token_type": "Bearer",
        }
        client.save_tokens(
            updated,
            connected_account="user@team.edu",
            expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        )
        return updated

    monkeypatch.setattr(client, "refresh_access_token", fake_refresh)
    notes_res = await client.list_recent_notes()
    assert called_refresh["count"] == 1
    assert len(notes_res.notes) == 1
    assert notes_res.notes[0].note_id == "n-9"

    # Now test hard 401 refresh failure clears tokens and raises WisprAuthExpiredError
    client2 = WisprMcpClient(config=WisprConfig(), db=isolated_db)
    client2.save_tokens(
        {
            "access_token": "expired-token",
            "refresh_token": "revoked-refresh",
            "oauth_metadata": {"token_endpoint": "https://auth.wisprflow.ai/token"},
            "client_info": {"client_id": "cid-1"},
        },
        expires_at=past_iso,
    )
    failing_http = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(400, json={"error": "invalid_grant"})
        )
    )
    async with failing_http:
        with pytest.raises(WisprAuthExpiredError):
            await client2.refresh_access_token(http_client=failing_http)

    assert client2.get_status().connected is False


@pytest.mark.asyncio
async def test_timeout_unreachable_and_not_found_map_to_safe_errors(isolated_db: DarnDatabase):
    secret_token = "super-secret-wispr-token-do-not-leak"

    def raise_timeout(_name: str, _args: Dict[str, Any]):
        raise asyncio.TimeoutError(f"Timed out with {secret_token}")

    def raise_connect(_name: str, _args: Dict[str, Any]):
        raise httpx.ConnectError(f"Cannot connect using {secret_token}")

    def return_not_found(_name: str, _args: Dict[str, Any]):
        return FakeCallToolResult(
            content=[FakeTextContent(text="404 meeting note not found")],
            isError=True,
        )

    for handler, expected_exc in [
        (raise_timeout, WisprTimeoutError),
        (raise_connect, WisprUnavailableError),
        (return_not_found, WisprNoteNotFoundError),
    ]:
        client = WisprMcpClient(
            config=WisprConfig(),
            db=isolated_db,
            transport=FakeWisprTransport(handler=handler),
        )
        client.save_tokens({"access_token": secret_token, "expires_in": 3600})
        with pytest.raises(expected_exc) as exc_info:
            await client.get_note("missing-1")
        assert secret_token not in str(exc_info.value)


@pytest.mark.asyncio
async def test_remote_transport_supports_two_tuple_streamable_http_client(monkeypatch: pytest.MonkeyPatch):
    from contextlib import asynccontextmanager
    from backend.integrations import wispr_client as wc

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def initialize(self):
            return None

        async def list_tools(self):
            return ["search_meetings", "get_meeting"]

    @asynccontextmanager
    async def fake_streamable(_url: str, **_kwargs):
        yield object(), object()

    monkeypatch.setattr(wc, "streamable_http_client", fake_streamable)
    monkeypatch.setattr(wc, "ClientSession", lambda _r, _w: FakeSession())

    transport = wc.McpRemoteWisprTransport("https://api.wisprflow.ai/connect/mcp", access_token="tok")
    tools = await transport.list_tools()
    assert tools == ["search_meetings", "get_meeting"]
