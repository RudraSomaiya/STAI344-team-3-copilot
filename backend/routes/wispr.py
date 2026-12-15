"""FastAPI Endpoints for Wispr Flow Notetaker Import & Auth (PRD v1.1 §9.3, §11.1, §14)."""

from __future__ import annotations

import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from backend import store
from backend.integrations.wispr_client import (
    DEFAULT_NOTES_LIMIT,
    MAX_NOTES_LIMIT,
    MAX_TRANSCRIPT_CHARS,
    WisprAuthExpiredError,
    WisprClientError,
    WisprMcpClient,
    WisprNotConnectedError,
    WisprNoteNotFoundError,
    WisprPolicyError,
    WisprTimeoutError,
    WisprUnavailableError,
    WisprValidationError,
)
from backend.schemas.wispr import (
    WisprConnectionStatusResponse,
    WisprConnectResponse,
    WisprDisconnectResponse,
    WisprNoteDetailResponse,
    WisprNoteListItem,
    WisprNotesResponse,
)

router = APIRouter(prefix="/wispr", tags=["wispr"])

_ERROR_STATUS_MAP = (
    (WisprNotConnectedError, 401),
    (WisprAuthExpiredError, 401),
    (WisprNoteNotFoundError, 404),
    (WisprValidationError, 422),
    (WisprPolicyError, 403),
    (WisprTimeoutError, 504),
    (WisprUnavailableError, 503),
)


def get_wispr_client() -> WisprMcpClient:
    """FastAPI dependency returning a Wispr Flow MCP client bound to the active DB."""
    return WisprMcpClient(db=store.get_db())


def _raise_http_for_wispr_error(exc: WisprClientError) -> None:
    status_code = 502
    for err_cls, mapped_status in _ERROR_STATUS_MAP:
        if isinstance(exc, err_cls):
            status_code = mapped_status
            break
    raise HTTPException(
        status_code=status_code,
        detail={"code": exc.safe_code, "message": str(exc)},
    ) from exc


def _check_reimport(note_id: str) -> Optional[str]:
    existing = store.get_db().find_meeting_by_source_note_id(note_id)
    return existing.id if existing is not None else None


@router.get("/status", response_model=WisprConnectionStatusResponse)
def wispr_status(client: WisprMcpClient = Depends(get_wispr_client)):
    """Return safe Wispr Flow OAuth connection status without leaking tokens."""
    status = client.get_status()
    return WisprConnectionStatusResponse(**status.to_dict())


@router.post("/connect", response_model=WisprConnectResponse)
async def wispr_connect(
    redirect_uri: Optional[str] = Query(default=None),
    client: WisprMcpClient = Depends(get_wispr_client),
):
    """Start OAuth 2.0 + PKCE browser sign-in flow against Wispr Flow remote MCP."""
    try:
        result = await client.start_oauth_flow(redirect_uri=redirect_uri)
    except WisprClientError as exc:
        _raise_http_for_wispr_error(exc)
    return WisprConnectResponse(
        authorization_url=result["authorization_url"],
        state=result["state"],
    )


@router.get("/callback", response_model=WisprConnectionStatusResponse)
async def wispr_callback(
    request: Request,
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    error_description: Optional[str] = Query(default=None),
    client: WisprMcpClient = Depends(get_wispr_client),
):
    """Complete OAuth callback, persist encrypted tokens, and redirect browser or return JSON."""
    wants_html = "text/html" in (request.headers.get("accept") or "").lower()
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/")

    if error:
        if wants_html:
            return RedirectResponse(url=f"{frontend_url}/settings?wispr=error")
        desc = error_description or error
        raise HTTPException(
            status_code=400,
            detail={"code": "WISPR_OAUTH_ERROR", "message": f"Wispr Flow sign-in declined: {desc}"},
        )
    try:
        status = await client.complete_oauth_flow(code=code or "", state=state or "")
    except WisprClientError as exc:
        if wants_html:
            return RedirectResponse(url=f"{frontend_url}/settings?wispr=error")
        _raise_http_for_wispr_error(exc)

    if wants_html:
        return RedirectResponse(url=f"{frontend_url}/settings?wispr=connected")
    return WisprConnectionStatusResponse(**status.to_dict())


@router.post("/disconnect", response_model=WisprDisconnectResponse)
def wispr_disconnect(client: WisprMcpClient = Depends(get_wispr_client)):
    """Revoke and delete stored Wispr Flow OAuth credentials locally (PRD §11.1)."""
    removed = client.disconnect()
    msg = (
        "Disconnected Wispr Flow account."
        if removed
        else "Wispr Flow was already disconnected."
    )
    return WisprDisconnectResponse(disconnected=removed, message=msg)


@router.get("/notes", response_model=WisprNotesResponse)
async def list_wispr_notes(
    limit: int = Query(default=DEFAULT_NOTES_LIMIT, ge=1, le=MAX_NOTES_LIMIT),
    client: WisprMcpClient = Depends(get_wispr_client),
):
    """Fetch recent Wispr Flow Notetaker meetings for the New Analysis dropdown."""
    try:
        listing = await client.list_recent_notes(limit=limit)
    except WisprClientError as exc:
        _raise_http_for_wispr_error(exc)

    items = []
    for note in listing.notes:
        existing_id = _check_reimport(note.note_id)
        items.append(
            WisprNoteListItem(
                note_id=note.note_id,
                title=note.title,
                date=note.date,
                duration=note.duration,
                duration_seconds=note.duration_seconds,
                already_imported=existing_id is not None,
                already_imported_meeting_id=existing_id,
            )
        )
    return WisprNotesResponse(connected=True, notes=items, empty_hint=listing.empty_hint)


@router.get("/notes/{note_id}", response_model=WisprNoteDetailResponse)
async def get_wispr_note(
    note_id: str,
    client: WisprMcpClient = Depends(get_wispr_client),
):
    """Fetch one Wispr Flow meeting note, enforce 15k char limit, and flag re-imports."""
    try:
        detail = await client.get_note(note_id)
    except WisprClientError as exc:
        _raise_http_for_wispr_error(exc)

    summary_text = (detail.summary or "").strip()
    if not summary_text:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "Imported Wispr Flow note is empty and cannot be analysed.",
            },
        )
    if len(summary_text) > MAX_TRANSCRIPT_CHARS:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "VALIDATION_ERROR",
                "message": (
                    f"Imported Wispr Flow note exceeds {MAX_TRANSCRIPT_CHARS} characters "
                    f"({len(summary_text)} characters)."
                ),
            },
        )

    existing_id = _check_reimport(detail.note_id)
    warning = (
        f"This Wispr Flow note was already imported in meeting {existing_id}."
        if existing_id is not None
        else None
    )
    return WisprNoteDetailResponse(
        note_id=detail.note_id,
        title=detail.title,
        date=detail.date,
        summary=summary_text,
        duration=detail.duration,
        duration_seconds=detail.duration_seconds,
        already_imported=existing_id is not None,
        already_imported_meeting_id=existing_id,
        reimport_warning=warning,
    )
