"""Wispr Flow Remote MCP Client Wrapper (PRD v1.1 §9.1, §9.2, §11.1, §12, §16).

Isolates all Wispr Flow remote MCP communication, OAuth token lifecycle,
read-only guardrails, and payload normalization inside one module so any
upstream Wispr Flow MCP tool or schema rename touches only this file.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Protocol, Tuple, runtime_checkable
from urllib.parse import urlencode

import httpx
import httpx2
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.auth.oauth2 import (
    PKCEParameters,
    TokenStorage,
    build_oauth_authorization_server_metadata_discovery_urls,
    build_protected_resource_metadata_discovery_urls,
    create_client_registration_request,
    create_oauth_metadata_request,
    handle_auth_metadata_response,
    handle_protected_resource_response,
    handle_registration_response,
)
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.auth import OAuthClientInformationFull, OAuthClientMetadata, OAuthToken
from pydantic import AnyUrl

from backend.db.models import IntegrationRecord
from backend.db.repository import DarnDatabase

logger = logging.getLogger("jira_copilot.wispr")

WISPR_SERVICE_NAME = "wispr_flow"
DEFAULT_WISPR_MCP_URL = "https://api.wisprflow.ai/connect/mcp"
DEFAULT_WISPR_REDIRECT_URI = "http://127.0.0.1:8000/api/v1/wispr/callback"
DEFAULT_TIMEOUT_SECONDS = 20.0
DEFAULT_NOTES_LIMIT = 20
MAX_NOTES_LIMIT = 50
MAX_TRANSCRIPT_CHARS = 15_000

DEFAULT_LIST_NOTES_TOOL = "list_meetings"
DEFAULT_GET_NOTE_TOOL = "get_meeting"

DEFAULT_LIST_TOOL_CANDIDATES: Tuple[str, ...] = (
    "list_meetings",
    "list_recent_meetings",
    "list_notes",
    "list_recent_notes",
    "get_meetings",
    "get_recent_meetings",
    "search_meetings",
    "search_notes",
)

DEFAULT_GET_TOOL_CANDIDATES: Tuple[str, ...] = (
    "get_meeting",
    "get_meeting_note",
    "get_meeting_summary",
    "get_note",
    "read_note",
    "read_meeting",
)

# PRD §11.1 & §12: strictly read-only Notetaker meetings/notes; never dictations or mutations.
FORBIDDEN_TOOL_TOKENS: Tuple[str, ...] = (
    "dictat",
    "delete",
    "remove",
    "create",
    "update",
    "edit",
    "write",
    "modify",
    "post",
    "send",
    "archive",
    "trash",
    "patch",
    "put",
)

EMPTY_NOTEBOOK_HINT = (
    "No recent Wispr Flow notes found. Make sure Notetaker and Cloud Sync are enabled in Wispr Flow."
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class WisprClientError(Exception):
    """Base error for Wispr Flow integration operations."""

    def __init__(self, message: str, *, safe_code: str = "WISPR_ERROR") -> None:
        super().__init__(message)
        self.safe_code = safe_code


class WisprNotConnectedError(WisprClientError):
    """Raised when Wispr Flow is not signed in / no OAuth token is stored."""

    def __init__(self, message: str = "Wispr Flow is not connected. Sign in from Settings first.") -> None:
        super().__init__(message, safe_code="WISPR_NOT_CONNECTED")


class WisprAuthExpiredError(WisprClientError):
    """Raised when stored Wispr Flow credentials expired and cannot be refreshed."""

    def __init__(self, message: str = "Wispr Flow sign-in expired. Please reconnect in Settings.") -> None:
        super().__init__(message, safe_code="WISPR_AUTH_EXPIRED")


class WisprTimeoutError(WisprClientError):
    """Raised when the remote Wispr Flow MCP server times out."""

    def __init__(self, message: str = "Wispr Flow timed out while fetching meeting notes.") -> None:
        super().__init__(message, safe_code="WISPR_TIMEOUT")


class WisprUnavailableError(WisprClientError):
    """Raised when the Wispr Flow remote MCP server or OAuth server is unreachable."""

    def __init__(self, message: str = "Wispr Flow is currently unavailable. You can still paste or upload notes.") -> None:
        super().__init__(message, safe_code="WISPR_UNAVAILABLE")


class WisprNoteNotFoundError(WisprClientError):
    """Raised when a chosen Wispr Flow note ID cannot be found."""

    def __init__(self, message: str = "The selected Wispr Flow note was not found.") -> None:
        super().__init__(message, safe_code="WISPR_NOTE_NOT_FOUND")


class WisprValidationError(WisprClientError):
    """Raised when inputs or normalized Wispr payloads fail validation."""

    def __init__(self, message: str) -> None:
        super().__init__(message, safe_code="WISPR_VALIDATION_ERROR")


class WisprPolicyError(WisprClientError):
    """Raised when an operation violates Wispr Flow read-only / no-dictation rules."""

    def __init__(self, message: str) -> None:
        super().__init__(message, safe_code="WISPR_POLICY_VIOLATION")


# ---------------------------------------------------------------------------
# Configuration & Data Models
# ---------------------------------------------------------------------------


@dataclass
class WisprConfig:
    """Server-side configuration for the Wispr Flow remote MCP integration."""

    mcp_url: str = DEFAULT_WISPR_MCP_URL
    oauth_redirect_uri: str = DEFAULT_WISPR_REDIRECT_URI
    oauth_client_id: Optional[str] = None
    oauth_client_secret: Optional[str] = None
    oauth_scope: Optional[str] = None
    client_name: str = "Jira Copilot"
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    list_notes_tool: Optional[str] = None
    get_note_tool: Optional[str] = None

    def __post_init__(self) -> None:
        # Per Wispr Flow docs, trailing slashes break remote MCP OAuth discovery.
        self.mcp_url = (self.mcp_url or DEFAULT_WISPR_MCP_URL).strip().rstrip("/")
        self.oauth_redirect_uri = (self.oauth_redirect_uri or DEFAULT_WISPR_REDIRECT_URI).strip()
        if self.timeout_seconds <= 0:
            self.timeout_seconds = DEFAULT_TIMEOUT_SECONDS

    @classmethod
    def from_env(cls, env_path: Optional[Path] = None) -> WisprConfig:
        """Load Wispr Flow client settings from environment or `.env`."""
        if env_path and env_path.is_file():
            load_dotenv(env_path)
        else:
            load_dotenv()

        raw_timeout = (os.getenv("WISPR_TIMEOUT_SECONDS") or "").strip()
        try:
            timeout = float(raw_timeout) if raw_timeout else DEFAULT_TIMEOUT_SECONDS
        except ValueError:
            timeout = DEFAULT_TIMEOUT_SECONDS

        return cls(
            mcp_url=(os.getenv("WISPR_MCP_URL") or DEFAULT_WISPR_MCP_URL).strip().rstrip("/"),
            oauth_redirect_uri=(os.getenv("WISPR_OAUTH_REDIRECT_URI") or DEFAULT_WISPR_REDIRECT_URI).strip(),
            oauth_client_id=(os.getenv("WISPR_OAUTH_CLIENT_ID") or "").strip() or None,
            oauth_client_secret=(os.getenv("WISPR_OAUTH_CLIENT_SECRET") or "").strip() or None,
            oauth_scope=(os.getenv("WISPR_OAUTH_SCOPE") or "").strip() or None,
            timeout_seconds=timeout,
            list_notes_tool=(os.getenv("WISPR_LIST_NOTES_TOOL") or "").strip() or None,
            get_note_tool=(os.getenv("WISPR_GET_NOTE_TOOL") or "").strip() or None,
        )


@dataclass
class WisprNoteSummary:
    """Dropdown metadata for a recent Wispr Flow Notetaker meeting (PRD §9.3 & §11.1)."""

    note_id: str
    title: str
    date: Optional[str] = None
    duration: Optional[str] = None
    duration_seconds: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class WisprNoteDetail:
    """Single Wispr Flow meeting note fetched on user selection (PRD §9.3 & §11.1)."""

    note_id: str
    title: str
    date: Optional[str] = None
    summary: str = ""
    duration: Optional[str] = None
    duration_seconds: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class WisprNoteListResult:
    """Normalized recent-notes response including an empty-notebook Cloud Sync hint."""

    notes: List[WisprNoteSummary]
    empty_hint: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "notes": [n.to_dict() for n in self.notes],
            "empty_hint": self.empty_hint,
        }


@dataclass
class WisprConnectionStatus:
    """Public connection status (never exposes raw access or refresh tokens)."""

    connected: bool
    connected_account: Optional[str] = None
    expires_at: Optional[str] = None
    needs_reauth: bool = False
    message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Transport Protocol & Real MCP SDK Implementation
# ---------------------------------------------------------------------------


@runtime_checkable
class WisprTransport(Protocol):
    """Protocol for an underlying Wispr Flow MCP transport (real or mocked)."""

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        ...


class _BearerTokenAuth(httpx2.Auth):
    """Attaches a decrypted Bearer token without ever logging it."""

    def __init__(self, access_token: str, token_type: str = "Bearer") -> None:
        self._access_token = access_token
        self._token_type = token_type or "Bearer"

    def auth_flow(self, request: httpx2.Request):
        request.headers["Authorization"] = f"{self._token_type} {self._access_token}"
        yield request


class McpRemoteWisprTransport:
    """Real Streamable HTTP MCP transport connecting to `https://api.wisprflow.ai/connect/mcp`."""

    def __init__(
        self,
        url: str,
        *,
        access_token: str,
        token_type: str = "Bearer",
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self.url = url.strip().rstrip("/")
        self._access_token = access_token
        self._token_type = token_type
        self._timeout_seconds = timeout_seconds

    @asynccontextmanager
    async def _open_session(self):
        http_client = httpx2.AsyncClient(
            auth=_BearerTokenAuth(self._access_token, self._token_type),
            timeout=httpx2.Timeout(self._timeout_seconds, connect=min(10.0, self._timeout_seconds)),
        )
        async with http_client:
            async with streamable_http_client(self.url, http_client=http_client) as streams:
                read_stream, write_stream = streams[0], streams[1]
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    yield session

    async def list_tools(self) -> Any:
        async def _op() -> Any:
            async with self._open_session() as session:
                return await session.list_tools()

        return await asyncio.wait_for(_op(), timeout=self._timeout_seconds)

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        async def _op() -> Any:
            async with self._open_session() as session:
                return await session.call_tool(name, arguments)

        return await asyncio.wait_for(_op(), timeout=self._timeout_seconds)


# ---------------------------------------------------------------------------
# Encrypted SQLite Token Storage (implements mcp TokenStorage Protocol)
# ---------------------------------------------------------------------------


class SqliteWisprTokenStorage(TokenStorage):
    """Stores Wispr Flow OAuth tokens and client metadata encrypted in SQLite via Task D1."""

    def __init__(self, db: DarnDatabase) -> None:
        self.db = db

    def load_raw_payload(self) -> Dict[str, Any]:
        return dict(self.db.get_integration_tokens(WISPR_SERVICE_NAME) or {})

    def save_raw_payload(
        self,
        payload: Dict[str, Any],
        *,
        connected_account: Optional[str] = None,
        expires_at: Optional[str] = None,
    ) -> IntegrationRecord:
        existing = self.db.get_integration(WISPR_SERVICE_NAME)
        resolved_account = connected_account if connected_account is not None else (
            existing.connected_account if existing else None
        )
        resolved_expiry = expires_at if expires_at is not None else (
            existing.expires_at if existing else None
        )
        return self.db.save_integration_connection(
            service=WISPR_SERVICE_NAME,
            connected_account=resolved_account,
            tokens=payload,
            expires_at=resolved_expiry,
        )

    async def get_tokens(self) -> Optional[OAuthToken]:
        payload = self.load_raw_payload()
        access_token = payload.get("access_token")
        if not access_token:
            return None
        return OAuthToken(
            access_token=str(access_token),
            token_type=str(payload.get("token_type") or "Bearer"),
            expires_in=payload.get("expires_in"),
            scope=payload.get("scope"),
            refresh_token=payload.get("refresh_token"),
        )

    async def set_tokens(self, tokens: OAuthToken) -> None:
        payload = self.load_raw_payload()
        payload.update(
            {
                "access_token": tokens.access_token,
                "token_type": tokens.token_type,
                "expires_in": tokens.expires_in,
                "scope": tokens.scope,
                "refresh_token": tokens.refresh_token or payload.get("refresh_token"),
            }
        )
        expires_at = _compute_expires_at(tokens.expires_in)
        self.save_raw_payload(payload, expires_at=expires_at)

    async def get_client_info(self) -> Optional[OAuthClientInformationFull]:
        payload = self.load_raw_payload()
        raw_info = payload.get("client_info")
        if not isinstance(raw_info, dict) or not raw_info.get("client_id"):
            return None
        return OAuthClientInformationFull.model_validate(raw_info)

    async def set_client_info(self, client_info: OAuthClientInformationFull) -> None:
        payload = self.load_raw_payload()
        payload["client_info"] = client_info.model_dump(mode="json", exclude_none=True)
        self.save_raw_payload(payload)


# ---------------------------------------------------------------------------
# Internal Helpers (Read-Only Guard, Normalization, Expiry & Error Mapping)
# ---------------------------------------------------------------------------


def _compute_expires_at(expires_in: Optional[int]) -> Optional[str]:
    if expires_in is None:
        return None
    try:
        seconds = int(expires_in)
    except (TypeError, ValueError):
        return None
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


def _parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _is_expired(expires_at: Optional[str], skew_seconds: int = 30) -> bool:
    dt = _parse_iso_datetime(expires_at)
    if dt is None:
        return False
    return datetime.now(timezone.utc) >= (dt - timedelta(seconds=skew_seconds))


def _assert_read_only_tool(tool_name: str) -> str:
    clean = (tool_name or "").strip()
    if not clean:
        raise WisprPolicyError("Wispr MCP tool name cannot be empty.")
    lowered = clean.lower()
    for token in FORBIDDEN_TOOL_TOKENS:
        if token in lowered:
            raise WisprPolicyError(
                f"Blocked Wispr MCP tool '{clean}': client is strictly read-only for Notetaker meetings."
            )
    return clean


def _parse_json_text(text: str) -> Any:
    stripped = (text or "").strip()
    if not stripped:
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        for opener, closer in (("{", "}"), ("[", "]")):
            start, end = stripped.find(opener), stripped.rfind(closer)
            if start != -1 and end > start:
                try:
                    return json.loads(stripped[start : end + 1])
                except json.JSONDecodeError:
                    pass
    return stripped


def _extract_tool_payload(raw_result: Any) -> Tuple[Any, bool]:
    """Normalize MCP CallToolResult or raw Python mock returns into (payload, is_error)."""
    if raw_result is None:
        return None, False

    if isinstance(raw_result, (dict, list, str)):
        return (_parse_json_text(raw_result) if isinstance(raw_result, str) else raw_result), False

    is_error = bool(getattr(raw_result, "isError", False))
    structured = getattr(raw_result, "structuredContent", None)
    if structured is not None:
        return structured, is_error

    content = getattr(raw_result, "content", None)
    if isinstance(content, list):
        texts: List[str] = []
        for item in content:
            text_val = item.get("text") if isinstance(item, dict) else getattr(item, "text", None)
            if text_val:
                texts.append(str(text_val))
        joined = "\n".join(texts).strip()
        return (_parse_json_text(joined) if joined else None), is_error

    return raw_result, is_error


def _normalize_date(raw_val: Any) -> Optional[str]:
    if raw_val is None:
        return None
    text = str(raw_val).strip()
    if not text:
        return None
    if len(text) >= 10 and text[4:5] == "-" and text[7:8] == "-":
        return text[:10]
    dt = _parse_iso_datetime(text)
    if dt is not None:
        return dt.date().isoformat()
    return text


def _normalize_duration(raw: Dict[str, Any]) -> Tuple[Optional[str], Optional[int]]:
    secs_val = raw.get("duration_seconds")
    if secs_val is None and isinstance(raw.get("duration"), (int, float)):
        secs_val = raw.get("duration")

    duration_seconds: Optional[int] = None
    if secs_val is not None:
        try:
            duration_seconds = max(0, int(secs_val))
        except (TypeError, ValueError):
            duration_seconds = None
    elif raw.get("duration_minutes") is not None:
        try:
            duration_seconds = max(0, int(float(raw["duration_minutes"]) * 60))
        except (TypeError, ValueError):
            duration_seconds = None

    raw_duration_text = raw.get("duration")
    if isinstance(raw_duration_text, str) and raw_duration_text.strip():
        return raw_duration_text.strip(), duration_seconds

    if duration_seconds is not None:
        if duration_seconds < 60:
            return f"{duration_seconds}s", duration_seconds
        minutes = round(duration_seconds / 60)
        return f"{minutes} min", duration_seconds

    return None, None


def _first_present(raw: Dict[str, Any], keys: Iterable[str]) -> Any:
    for key in keys:
        if key in raw and raw[key] is not None:
            val = raw[key]
            if isinstance(val, str) and not val.strip():
                continue
            return val
    return None


def _extract_note_list(payload: Any) -> List[Dict[str, Any]]:
    if payload is None:
        return []
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("notes", "meetings", "items", "results", "data"):
            candidate = payload.get(key)
            if isinstance(candidate, list):
                return [item for item in candidate if isinstance(item, dict)]
            if isinstance(candidate, dict):
                nested = _extract_note_list(candidate)
                if nested:
                    return nested
        if _first_present(payload, ("note_id", "id", "meeting_id", "uuid")) is not None:
            return [payload]
    return []


def _normalize_note_summary(raw: Dict[str, Any]) -> WisprNoteSummary:
    note_id = _first_present(raw, ("note_id", "id", "meeting_id", "uuid"))
    if note_id is None:
        raise WisprValidationError("Wispr note item is missing a note ID.")
    title = _first_present(raw, ("title", "name", "subject", "topic")) or "Untitled Meeting"
    date = _normalize_date(
        _first_present(raw, ("date", "meeting_date", "started_at", "start_time", "created_at"))
    )
    duration, duration_seconds = _normalize_duration(raw)
    return WisprNoteSummary(
        note_id=str(note_id).strip(),
        title=str(title).strip(),
        date=date,
        duration=duration,
        duration_seconds=duration_seconds,
    )


def _normalize_note_detail(payload: Any, fallback_note_id: str) -> WisprNoteDetail:
    if isinstance(payload, str):
        return WisprNoteDetail(
            note_id=fallback_note_id,
            title="Imported Wispr Meeting",
            date=None,
            summary=payload.strip(),
        )
    if not isinstance(payload, dict):
        raise WisprValidationError("Unexpected response format from Wispr Flow note lookup.")

    note_obj = payload
    for wrapper_key in ("note", "meeting", "data", "result"):
        if isinstance(payload.get(wrapper_key), dict):
            note_obj = payload[wrapper_key]
            break

    note_id = _first_present(note_obj, ("note_id", "id", "meeting_id", "uuid")) or fallback_note_id
    title = _first_present(note_obj, ("title", "name", "subject", "topic")) or "Untitled Meeting"
    date = _normalize_date(
        _first_present(note_obj, ("date", "meeting_date", "started_at", "start_time", "created_at"))
    )
    summary_raw = _first_present(
        note_obj,
        ("summary", "notes", "content", "markdown", "body", "transcript", "brief"),
    )
    duration, duration_seconds = _normalize_duration(note_obj)
    return WisprNoteDetail(
        note_id=str(note_id).strip(),
        title=str(title).strip(),
        date=date,
        summary=str(summary_raw).strip() if summary_raw is not None else "",
        duration=duration,
        duration_seconds=duration_seconds,
    )


def _classify_exception(exc: Exception) -> WisprClientError:
    """Translate HTTP/MCP/asyncio transport exceptions into safe domain errors."""
    if isinstance(exc, WisprClientError):
        return exc
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError, httpx.TimeoutException, httpx2.TimeoutException)):
        return WisprTimeoutError()
    if isinstance(exc, (httpx.HTTPStatusError, httpx2.HTTPStatusError)):
        status = exc.response.status_code
        if status in (401, 403):
            return WisprAuthExpiredError()
        if status == 404:
            return WisprNoteNotFoundError()
        return WisprUnavailableError(f"Wispr Flow returned HTTP {status}.")
    msg = str(exc).lower()
    if any(tok in msg for tok in ("401", "unauthorized", "invalid_token", "token expired", "invalid_grant")):
        return WisprAuthExpiredError()
    if any(tok in msg for tok in ("not found", "404", "no note", "unknown note")):
        return WisprNoteNotFoundError()
    if isinstance(exc, (httpx.RequestError, httpx2.RequestError, ConnectionError, OSError)):
        return WisprUnavailableError()
    return WisprUnavailableError("Failed to communicate with Wispr Flow MCP server.")


# ---------------------------------------------------------------------------
# Wispr Flow Remote MCP Client Wrapper
# ---------------------------------------------------------------------------


class WisprMcpClient:
    """Strictly read-only Wispr Flow remote MCP client (single-module isolation)."""

    def __init__(
        self,
        config: Optional[WisprConfig] = None,
        db: Optional[DarnDatabase] = None,
        *,
        transport: Optional[WisprTransport] = None,
        transport_factory: Optional[Callable[[str, str], WisprTransport]] = None,
    ) -> None:
        self.config = config or WisprConfig.from_env()
        self.db = db or DarnDatabase()
        self.storage = SqliteWisprTokenStorage(self.db)
        self._explicit_transport = transport
        self._transport_factory = transport_factory

    # ------------------------------------------------------------------
    # Connection status & encrypted token management
    # ------------------------------------------------------------------

    def get_status(self) -> WisprConnectionStatus:
        """Return safe connection status without exposing decrypted secrets."""
        record = self.db.get_integration(WISPR_SERVICE_NAME)
        payload = self.storage.load_raw_payload()
        has_access_token = bool(payload.get("access_token"))
        if record is None or not has_access_token:
            return WisprConnectionStatus(
                connected=False,
                connected_account=None,
                expires_at=None,
                needs_reauth=False,
                message="Wispr Flow is not connected.",
            )

        has_refresh = bool(payload.get("refresh_token"))
        if _is_expired(record.expires_at) and not has_refresh:
            return WisprConnectionStatus(
                connected=False,
                connected_account=record.connected_account,
                expires_at=record.expires_at,
                needs_reauth=True,
                message="Wispr Flow sign-in expired. Please reconnect.",
            )

        return WisprConnectionStatus(
            connected=True,
            connected_account=record.connected_account,
            expires_at=record.expires_at,
            needs_reauth=False,
            message="Connected to Wispr Flow.",
        )

    def save_tokens(
        self,
        tokens: Dict[str, Any],
        *,
        connected_account: Optional[str] = None,
        expires_at: Optional[str] = None,
    ) -> IntegrationRecord:
        """Encrypt and save OAuth tokens into SQLite `integrations` table."""
        if not tokens.get("access_token"):
            raise WisprValidationError("OAuth token payload must include 'access_token'.")
        payload = self.storage.load_raw_payload()
        payload.update(tokens)
        resolved_expiry = expires_at or _compute_expires_at(tokens.get("expires_in"))
        return self.storage.save_raw_payload(
            payload,
            connected_account=connected_account,
            expires_at=resolved_expiry,
        )

    def disconnect(self) -> bool:
        """Revoke and delete locally stored encrypted Wispr Flow OAuth credentials."""
        return self.db.disconnect_integration(WISPR_SERVICE_NAME)

    # ------------------------------------------------------------------
    # OAuth 2.0 + PKCE browser flow & token refresh (MCP SDK helpers)
    # ------------------------------------------------------------------

    @staticmethod
    async def _send_mcp_request(http_client: httpx.AsyncClient, mcp_req: Any) -> httpx.Response:
        """Bridge `mcp.client.auth.oauth2` (`httpx2.Request`) requests onto caller's `httpx.AsyncClient`."""
        kwargs: Dict[str, Any] = {"headers": dict(mcp_req.headers)}
        if getattr(mcp_req, "content", None):
            kwargs["content"] = mcp_req.content
        return await http_client.request(mcp_req.method, str(mcp_req.url), **kwargs)

    async def _discover_oauth_metadata(
        self,
        http_client: httpx.AsyncClient,
    ) -> Tuple[Optional[Any], Any]:
        """Discover RFC 9728 protected resource & RFC 8414 auth server metadata."""
        auth_server_url: Optional[str] = None
        protected_resource = None

        for url in build_protected_resource_metadata_discovery_urls(None, self.config.mcp_url):
            req = create_oauth_metadata_request(url)
            resp = await self._send_mcp_request(http_client, req)
            protected_resource = await handle_protected_resource_response(resp)
            if protected_resource is not None:
                if getattr(protected_resource, "authorization_servers", None):
                    auth_server_url = str(protected_resource.authorization_servers[0]).rstrip("/")
                break

        auth_metadata = None
        for url in build_oauth_authorization_server_metadata_discovery_urls(
            auth_server_url, self.config.mcp_url
        ):
            req = create_oauth_metadata_request(url)
            resp = await self._send_mcp_request(http_client, req)
            should_continue, parsed = await handle_auth_metadata_response(resp)
            if parsed is not None:
                auth_metadata = parsed
                break
            if not should_continue:
                break

        if auth_metadata is None or not getattr(auth_metadata, "authorization_endpoint", None):
            raise WisprUnavailableError("Could not discover Wispr Flow OAuth endpoints.")
        return protected_resource, auth_metadata

    async def start_oauth_flow(
        self,
        *,
        redirect_uri: Optional[str] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> Dict[str, str]:
        """Begin OAuth 2.0 + PKCE authorization and return `{authorization_url, state}`."""
        effective_redirect = (redirect_uri or self.config.oauth_redirect_uri).strip()
        owns_client = http_client is None
        client = http_client or httpx.AsyncClient(timeout=self.config.timeout_seconds)
        try:
            protected_resource, auth_metadata = await self._discover_oauth_metadata(client)

            client_info = await self.storage.get_client_info()
            client_id = self.config.oauth_client_id or (client_info.client_id if client_info else None)
            client_secret = self.config.oauth_client_secret or (
                client_info.client_secret if client_info else None
            )

            if not client_id:
                if not getattr(auth_metadata, "registration_endpoint", None):
                    raise WisprUnavailableError(
                        "Wispr Flow OAuth dynamic client registration is unavailable and WISPR_OAUTH_CLIENT_ID is unset."
                    )
                client_metadata = OAuthClientMetadata(
                    client_name=self.config.client_name,
                    redirect_uris=[AnyUrl(effective_redirect)],
                    grant_types=["authorization_code", "refresh_token"],
                )
                reg_req = create_client_registration_request(
                    auth_metadata,
                    client_metadata,
                    str(auth_metadata.issuer).rstrip("/"),
                )
                reg_resp = await self._send_mcp_request(client, reg_req)
                registered = await handle_registration_response(reg_resp)
                await self.storage.set_client_info(registered)
                client_id = registered.client_id
                client_secret = registered.client_secret

            pkce = PKCEParameters.generate()
            state = secrets.token_urlsafe(32)
            scope = self.config.oauth_scope
            if not scope and protected_resource and getattr(protected_resource, "scopes_supported", None):
                scope = " ".join(protected_resource.scopes_supported)

            payload = self.storage.load_raw_payload()
            payload["oauth_metadata"] = {
                "authorization_endpoint": str(auth_metadata.authorization_endpoint),
                "token_endpoint": str(auth_metadata.token_endpoint),
            }
            payload["pending_oauth"] = {
                "state": state,
                "code_verifier": pkce.code_verifier,
                "redirect_uri": effective_redirect,
                "token_endpoint": str(auth_metadata.token_endpoint),
                "client_id": client_id,
                "client_secret": client_secret,
            }
            self.storage.save_raw_payload(payload)

            query: Dict[str, str] = {
                "response_type": "code",
                "client_id": client_id,
                "redirect_uri": effective_redirect,
                "code_challenge": pkce.code_challenge,
                "code_challenge_method": "S256",
                "state": state,
                "resource": self.config.mcp_url,
            }
            if scope:
                query["scope"] = scope

            auth_endpoint = str(auth_metadata.authorization_endpoint)
            separator = "&" if "?" in auth_endpoint else "?"
            return {
                "authorization_url": f"{auth_endpoint}{separator}{urlencode(query)}",
                "state": state,
            }
        except WisprClientError:
            raise
        except Exception as exc:
            logger.warning("Wispr OAuth start failed: %s", type(exc).__name__)
            raise _classify_exception(exc) from exc
        finally:
            if owns_client:
                await client.aclose()

    async def complete_oauth_flow(
        self,
        *,
        code: str,
        state: str,
        connected_account: Optional[str] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> WisprConnectionStatus:
        """Exchange the authorization code for OAuth tokens and persist them encrypted."""
        if not code or not state:
            raise WisprValidationError("Both authorization code and state are required.")

        payload = self.storage.load_raw_payload()
        pending = payload.get("pending_oauth")
        if not isinstance(pending, dict) or not secrets.compare_digest(
            str(pending.get("state") or ""), str(state)
        ):
            raise WisprValidationError("Invalid or expired Wispr Flow OAuth state.")

        token_data: Dict[str, str] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": str(pending["redirect_uri"]),
            "client_id": str(pending["client_id"]),
            "code_verifier": str(pending["code_verifier"]),
            "resource": self.config.mcp_url,
        }
        if pending.get("client_secret"):
            token_data["client_secret"] = str(pending["client_secret"])

        owns_client = http_client is None
        client = http_client or httpx.AsyncClient(timeout=self.config.timeout_seconds)
        try:
            resp = await client.post(str(pending["token_endpoint"]), data=token_data)
            if resp.status_code >= 400:
                raise WisprAuthExpiredError("Wispr Flow rejected the authorization code exchange.")
            parsed = resp.json()
            if not isinstance(parsed, dict) or not parsed.get("access_token"):
                raise WisprAuthExpiredError("Wispr Flow OAuth response did not contain an access token.")

            payload.pop("pending_oauth", None)
            payload.update(
                {
                    "access_token": parsed["access_token"],
                    "token_type": parsed.get("token_type", "Bearer"),
                    "expires_in": parsed.get("expires_in"),
                    "scope": parsed.get("scope"),
                    "refresh_token": parsed.get("refresh_token") or payload.get("refresh_token"),
                }
            )
            expires_at = _compute_expires_at(parsed.get("expires_in"))
            resolved_account = connected_account or parsed.get("account") or parsed.get("email")
            self.storage.save_raw_payload(
                payload,
                connected_account=resolved_account,
                expires_at=expires_at,
            )
            return self.get_status()
        except WisprClientError:
            raise
        except Exception as exc:
            logger.warning("Wispr OAuth callback exchange failed: %s", type(exc).__name__)
            raise _classify_exception(exc) from exc
        finally:
            if owns_client:
                await client.aclose()

    async def refresh_access_token(
        self,
        *,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> Dict[str, Any]:
        """Refresh the stored Wispr Flow OAuth token using its `refresh_token`."""
        payload = self.storage.load_raw_payload()
        refresh_token = payload.get("refresh_token")
        if not refresh_token:
            raise WisprAuthExpiredError()

        meta = payload.get("oauth_metadata") or {}
        client_info = payload.get("client_info") or {}
        token_endpoint = meta.get("token_endpoint") or payload.get("token_endpoint")
        client_id = self.config.oauth_client_id or client_info.get("client_id") or payload.get("client_id")
        if not token_endpoint or not client_id:
            raise WisprAuthExpiredError("Missing OAuth refresh configuration. Please reconnect Wispr Flow.")

        form_data: Dict[str, str] = {
            "grant_type": "refresh_token",
            "refresh_token": str(refresh_token),
            "client_id": str(client_id),
        }
        client_secret = self.config.oauth_client_secret or client_info.get("client_secret")
        if client_secret:
            form_data["client_secret"] = str(client_secret)

        owns_client = http_client is None
        client = http_client or httpx.AsyncClient(timeout=self.config.timeout_seconds)
        try:
            resp = await client.post(str(token_endpoint), data=form_data)
            if resp.status_code in (400, 401, 403):
                # Clear unusable access token while keeping integration row state obvious
                payload.pop("access_token", None)
                payload.pop("refresh_token", None)
                self.storage.save_raw_payload(payload)
                raise WisprAuthExpiredError()
            resp.raise_for_status()
            parsed = resp.json()
            if not isinstance(parsed, dict) or not parsed.get("access_token"):
                raise WisprAuthExpiredError()

            payload.update(
                {
                    "access_token": parsed["access_token"],
                    "token_type": parsed.get("token_type", "Bearer"),
                    "expires_in": parsed.get("expires_in"),
                    "scope": parsed.get("scope") or payload.get("scope"),
                    "refresh_token": parsed.get("refresh_token") or refresh_token,
                }
            )
            expires_at = _compute_expires_at(parsed.get("expires_in"))
            self.storage.save_raw_payload(payload, expires_at=expires_at)
            return payload
        except WisprClientError:
            raise
        except Exception as exc:
            logger.warning("Wispr OAuth token refresh failed: %s", type(exc).__name__)
            raise _classify_exception(exc) from exc
        finally:
            if owns_client:
                await client.aclose()

    # ------------------------------------------------------------------
    # Transport resolution & safe tool execution
    # ------------------------------------------------------------------

    async def _ensure_valid_credentials(self) -> Tuple[str, str]:
        record = self.db.get_integration(WISPR_SERVICE_NAME)
        payload = self.storage.load_raw_payload()
        access_token = payload.get("access_token")
        if not access_token:
            raise WisprNotConnectedError()

        if record and _is_expired(record.expires_at):
            if payload.get("refresh_token"):
                refreshed = await self.refresh_access_token()
                access_token = refreshed["access_token"]
                payload = refreshed
            else:
                raise WisprAuthExpiredError()

        return str(access_token), str(payload.get("token_type") or "Bearer")

    def _build_transport(self, access_token: str, token_type: str) -> WisprTransport:
        if self._explicit_transport is not None:
            return self._explicit_transport
        if self._transport_factory is not None:
            return self._transport_factory(access_token, token_type)
        return McpRemoteWisprTransport(
            self.config.mcp_url,
            access_token=access_token,
            token_type=token_type,
            timeout_seconds=self.config.timeout_seconds,
        )

    async def _discover_tools(self, transport: WisprTransport) -> Optional[Dict[str, Optional[Dict[str, Any]]]]:
        list_fn = getattr(transport, "list_tools", None)
        if not callable(list_fn):
            return None
        try:
            listed = await list_fn()
        except Exception:
            return None

        raw_tools = listed.get("tools") if isinstance(listed, dict) else getattr(listed, "tools", listed)
        if not isinstance(raw_tools, list):
            return None
        tools: Dict[str, Optional[Dict[str, Any]]] = {}
        for item in raw_tools:
            name = item.get("name") if isinstance(item, dict) else getattr(item, "name", None)
            schema = item.get("inputSchema") if isinstance(item, dict) else getattr(item, "inputSchema", None)
            if name:
                tools[str(name)] = schema if isinstance(schema, dict) else None
        return tools

    def _select_tool_name(
        self,
        configured: Optional[str],
        candidates: Tuple[str, ...],
        available_tools: Optional[List[str]],
    ) -> str:
        if configured:
            return _assert_read_only_tool(configured)

        if available_tools:
            available_map = {t.lower(): t for t in available_tools}
            for candidate in candidates:
                matched = available_map.get(candidate.lower())
                if matched:
                    return _assert_read_only_tool(matched)
            # Secondary match: read-only tool containing meeting/note keywords
            for tool in available_tools:
                lowered = tool.lower()
                if any(tok in lowered for tok in FORBIDDEN_TOOL_TOKENS):
                    continue
                if any(k in lowered for k in ("meeting", "note")) and any(
                    v in lowered for v in ("list", "get", "read", "search", "fetch")
                ):
                    if candidates is DEFAULT_LIST_TOOL_CANDIDATES and any(
                        v in lowered for v in ("list", "search", "recent")
                    ):
                        return _assert_read_only_tool(tool)
                    if candidates is DEFAULT_GET_TOOL_CANDIDATES and any(
                        v in lowered for v in ("get", "read", "fetch")
                    ):
                        return _assert_read_only_tool(tool)

        return _assert_read_only_tool(candidates[0])

    @staticmethod
    def _adapt_get_note_arguments(
        note_id: str,
        tool_name: str,
        input_schema: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        props = input_schema.get("properties") if isinstance(input_schema, dict) else None
        if isinstance(props, dict) and props:
            for key in ("note_id", "meeting_id", "id", "uuid"):
                if key in props:
                    return {key: note_id}
        if "meeting" in tool_name.lower() and "note" not in tool_name.lower():
            return {"meeting_id": note_id}
        return {"note_id": note_id}

    @staticmethod
    def _adapt_list_arguments(
        limit: int,
        input_schema: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        props = input_schema.get("properties") if isinstance(input_schema, dict) else None
        if isinstance(props, dict) and props:
            for key in ("limit", "max_results", "page_size", "count"):
                if key in props:
                    return {key: limit}
            if "limit" not in props:
                return {}
        return {"limit": limit}

    async def _call_read_tool(
        self,
        *,
        configured_name: Optional[str],
        candidates: Tuple[str, ...],
        build_args: Callable[[str, Optional[Dict[str, Any]]], Dict[str, Any]],
    ) -> Any:
        access_token, token_type = await self._ensure_valid_credentials()

        async def _execute(tok: str, tok_type: str) -> Any:
            transport = self._build_transport(tok, tok_type)
            discovered = await self._discover_tools(transport)
            available = list(discovered.keys()) if discovered is not None else None
            tool_name = self._select_tool_name(configured_name, candidates, available)
            _assert_read_only_tool(tool_name)
            schema = discovered.get(tool_name) if discovered else None
            arguments = build_args(tool_name, schema)
            return await transport.call_tool(tool_name, arguments)

        try:
            raw_result = await _execute(access_token, token_type)
        except Exception as first_exc:
            classified = _classify_exception(first_exc)
            if isinstance(classified, WisprAuthExpiredError):
                payload = self.storage.load_raw_payload()
                if payload.get("refresh_token"):
                    refreshed = await self.refresh_access_token()
                    try:
                        raw_result = await _execute(
                            str(refreshed["access_token"]),
                            str(refreshed.get("token_type") or "Bearer"),
                        )
                    except Exception as retry_exc:
                        raise _classify_exception(retry_exc) from retry_exc
                else:
                    raise classified from first_exc
            else:
                raise classified from first_exc

        payload, is_error = _extract_tool_payload(raw_result)
        if is_error:
            err_msg = payload if isinstance(payload, str) else json.dumps(payload or {})
            lowered = err_msg.lower()
            if any(tok in lowered for tok in ("401", "unauthorized", "expired", "invalid_token")):
                raise WisprAuthExpiredError()
            if any(tok in lowered for tok in ("not found", "404", "missing")):
                raise WisprNoteNotFoundError()
            raise WisprUnavailableError("Wispr Flow returned an error while reading notes.")

        return payload

    # ------------------------------------------------------------------
    # Public Read-Only Wispr Flow Operations (PRD §9.3 & §11.1)
    # ------------------------------------------------------------------

    async def list_recent_notes(self, limit: int = DEFAULT_NOTES_LIMIT) -> WisprNoteListResult:
        """Fetch recent Notetaker meeting summaries for the New Analysis dropdown."""
        safe_limit = max(1, min(int(limit), MAX_NOTES_LIMIT))
        payload = await self._call_read_tool(
            configured_name=self.config.list_notes_tool,
            candidates=DEFAULT_LIST_TOOL_CANDIDATES,
            build_args=lambda _tool, schema: self._adapt_list_arguments(safe_limit, schema),
        )
        raw_items = _extract_note_list(payload)
        notes = [_normalize_note_summary(item) for item in raw_items[:safe_limit]]
        hint = EMPTY_NOTEBOOK_HINT if not notes else None
        return WisprNoteListResult(notes=notes, empty_hint=hint)

    async def get_note(self, note_id: str) -> WisprNoteDetail:
        """Fetch a single Wispr Flow meeting note (title, date, summary) by note ID."""
        clean_id = (note_id or "").strip()
        if not clean_id:
            raise WisprValidationError("Wispr note ID is required.")

        payload = await self._call_read_tool(
            configured_name=self.config.get_note_tool,
            candidates=DEFAULT_GET_TOOL_CANDIDATES,
            build_args=lambda tool_name, schema: self._adapt_get_note_arguments(clean_id, tool_name, schema),
        )
        if payload is None:
            raise WisprNoteNotFoundError()
        return _normalize_note_detail(payload, fallback_note_id=clean_id)
