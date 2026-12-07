"""API Schemas Package (PRD §7.1 & §9.3)."""

from backend.schemas.apply import (
    ActionResultItem,
    ApplyResponse,
    ErrorDetail,
    ErrorResponse,
)
from backend.schemas.wispr import (
    WisprConnectionStatusResponse,
    WisprConnectResponse,
    WisprDisconnectResponse,
    WisprNoteDetailResponse,
    WisprNoteListItem,
    WisprNotesResponse,
)

__all__ = [
    "ActionResultItem",
    "ApplyResponse",
    "ErrorDetail",
    "ErrorResponse",
    "WisprConnectResponse",
    "WisprConnectionStatusResponse",
    "WisprDisconnectResponse",
    "WisprNoteDetailResponse",
    "WisprNoteListItem",
    "WisprNotesResponse",
]
