"""Pydantic Schemas for Wispr Flow Integration Routes (PRD v1.1 §9.3, §11.1, §14)."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel


class WisprConnectionStatusResponse(BaseModel):
    """Connection status returned to Settings / New Analysis without exposing tokens."""

    connected: bool
    connected_account: Optional[str] = None
    expires_at: Optional[str] = None
    needs_reauth: bool = False
    message: Optional[str] = None


class WisprConnectResponse(BaseModel):
    """Authorization URL and CSRF state returned when starting Wispr OAuth connect."""

    authorization_url: str
    state: str


class WisprDisconnectResponse(BaseModel):
    """Confirmation after revoking stored encrypted Wispr Flow credentials."""

    disconnected: bool
    message: str


class WisprNoteListItem(BaseModel):
    """Single recent Wispr Flow Notetaker entry for the New Analysis dropdown."""

    note_id: str
    title: str
    date: Optional[str] = None
    duration: Optional[str] = None
    duration_seconds: Optional[int] = None
    already_imported: bool = False
    already_imported_meeting_id: Optional[str] = None


class WisprNotesResponse(BaseModel):
    """Recent Wispr Flow meeting list response with optional Cloud Sync hint."""

    connected: bool = True
    notes: List[WisprNoteListItem] = []
    empty_hint: Optional[str] = None


class WisprNoteDetailResponse(BaseModel):
    """Single Wispr Flow note detail used to prefill New Analysis and flag re-imports."""

    note_id: str
    title: str
    date: Optional[str] = None
    summary: str
    duration: Optional[str] = None
    duration_seconds: Optional[int] = None
    already_imported: bool = False
    already_imported_meeting_id: Optional[str] = None
    reimport_warning: Optional[str] = None
