"""External Integration Clients Package (PRD v1.1 §11).

Houses dedicated remote client wrappers so external API/MCP changes are isolated
to a single module per service:
- `wispr_client`: Strictly read-only Wispr Flow Notetaker remote MCP client.
"""

from backend.integrations.wispr_client import (
    DEFAULT_GET_NOTE_TOOL,
    DEFAULT_LIST_NOTES_TOOL,
    DEFAULT_WISPR_MCP_URL,
    EMPTY_NOTEBOOK_HINT,
    MAX_NOTES_LIMIT,
    MAX_TRANSCRIPT_CHARS,
    WISPR_SERVICE_NAME,
    McpRemoteWisprTransport,
    SqliteWisprTokenStorage,
    WisprAuthExpiredError,
    WisprClientError,
    WisprConfig,
    WisprConnectionStatus,
    WisprMcpClient,
    WisprNotConnectedError,
    WisprNoteDetail,
    WisprNoteListResult,
    WisprNoteNotFoundError,
    WisprNoteSummary,
    WisprPolicyError,
    WisprTimeoutError,
    WisprTransport,
    WisprUnavailableError,
    WisprValidationError,
)

__all__ = [
    "DEFAULT_GET_NOTE_TOOL",
    "DEFAULT_LIST_NOTES_TOOL",
    "DEFAULT_WISPR_MCP_URL",
    "EMPTY_NOTEBOOK_HINT",
    "MAX_NOTES_LIMIT",
    "MAX_TRANSCRIPT_CHARS",
    "McpRemoteWisprTransport",
    "SqliteWisprTokenStorage",
    "WISPR_SERVICE_NAME",
    "WisprAuthExpiredError",
    "WisprClientError",
    "WisprConfig",
    "WisprConnectionStatus",
    "WisprMcpClient",
    "WisprNotConnectedError",
    "WisprNoteDetail",
    "WisprNoteListResult",
    "WisprNoteNotFoundError",
    "WisprNoteSummary",
    "WisprPolicyError",
    "WisprTimeoutError",
    "WisprTransport",
    "WisprUnavailableError",
    "WisprValidationError",
]
