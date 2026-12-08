"""Jira MCP Client Wrapper.

Manages the lifecycle of the community `mcp-atlassian` server via stdio using uvx.
Enforces that only the 7 approved Jira tools are exposed. No delete tools are ever enabled.
Supports long-lived session reuse, async locking, and safe broken-pipe reconnection.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Protocol, runtime_checkable

import anyio
from mcp import Client, StdioServerParameters

from backend.jira.config import JiraConfig

logger = logging.getLogger(__name__)

# The 7 approved Jira MCP tools from PRD Section 6 & 9.4. No delete functionality.
ENABLED_JIRA_TOOLS: List[str] = [
    "jira_search",
    "jira_get_issue",
    "jira_create_issue",
    "jira_update_issue",
    "jira_get_transitions",
    "jira_transition_issue",
    "jira_add_comment",
]

READ_ONLY_JIRA_TOOLS = frozenset({"jira_search", "jira_get_issue", "jira_get_transitions"})

MAX_TOOL_RESULT_CHARS: int = 100_000
MAX_SEARCH_RESULT_CHARS: int = 100_000


@dataclass
class McpToolResult:
    """Standardized representation of an MCP tool call outcome."""
    tool_name: str
    arguments: Dict[str, Any]
    success: bool
    output_text: str
    data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


@runtime_checkable
class McpTransportClient(Protocol):
    """Protocol for an underlying MCP client to allow straightforward test mocking."""
    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        ...


def parse_json_safely(text: str) -> Dict[str, Any]:
    """Parse JSON safely from raw tool text, returning an empty dict on decode error."""
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Check if JSON is embedded in Markdown or text
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
    return {}


def find_first_key(obj: Any, target_key: str) -> Any:
    """Find the first matching key anywhere in a nested JSON dictionary or list."""
    if isinstance(obj, dict):
        if target_key in obj:
            return obj[target_key]
        for v in obj.values():
            found = find_first_key(v, target_key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = find_first_key(item, target_key)
            if found is not None:
                return found
    return None


def _is_connection_error(exc: Exception) -> bool:
    """True when an MCP call failed because the underlying stdio pipe/stream died."""
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        return False
    if isinstance(
        exc,
        (
            BrokenPipeError,
            ConnectionError,
            EOFError,
            anyio.ClosedResourceError,
            anyio.BrokenResourceError,
        ),
    ):
        return True
    msg = str(exc).lower()
    return any(tok in msg for tok in ("broken pipe", "closed stream", "stream closed", "eof"))


class JiraMcpClient:
    """Manages communication with the mcp-atlassian server."""

    def __init__(
        self,
        config: JiraConfig,
        transport: Optional[McpTransportClient] = None,
        transport_factory: Optional[Callable[[], Any]] = None,
    ):
        self.config = config
        self._transport = transport
        self._transport_factory = transport_factory
        self._client_context: Optional[Any] = None
        self._lock: Optional[asyncio.Lock] = None
        self._lock_loop: Optional[asyncio.AbstractEventLoop] = None
        self.connect_count: int = 0

    @property
    def is_connected(self) -> bool:
        """Whether an active transport or pre-configured mock is ready."""
        return self._transport is not None

    def _get_lock(self) -> asyncio.Lock:
        """Lazily bind an asyncio.Lock to the active event loop."""
        loop = asyncio.get_running_loop()
        if self._lock is None or self._lock_loop is not loop:
            self._lock = asyncio.Lock()
            self._lock_loop = loop
        return self._lock

    def _can_reconnect(self) -> bool:
        """True if client manages its own connection lifecycle (stdio or transport_factory)."""
        return self._client_context is not None or self._transport_factory is not None or self._transport is None

    def get_server_parameters(self) -> StdioServerParameters:
        """Construct server parameters for spawning mcp-atlassian via uvx."""
        self.config.validate_credentials()
        env = {
            "JIRA_URL": self.config.jira_url,
            "JIRA_USERNAME": self.config.jira_username,
            "JIRA_API_TOKEN": self.config.jira_api_token,
            "JIRA_PROJECTS_FILTER": self.config.projects_filter,
            "ENABLED_TOOLS": ",".join(ENABLED_JIRA_TOOLS),
        }
        return StdioServerParameters(command="uvx", args=["mcp-atlassian"], env=env)

    async def connect(self) -> None:
        """Establish connection to the live MCP server once if not already connected."""
        if self._transport is not None:
            return
        async with self._get_lock():
            if self._transport is not None:
                return
            if self._transport_factory is not None:
                created = self._transport_factory()
                self._transport = await created if inspect.isawaitable(created) else created
                self.connect_count += 1
                return
            params = self.get_server_parameters()
            self._client_context = Client(params)
            self._transport = await self._client_context.__aenter__()
            self.connect_count += 1

    async def disconnect(self) -> None:
        """Gracefully disconnect from the MCP server."""
        ctx = self._client_context
        self._client_context = None
        self._transport = None
        if ctx:
            try:
                await ctx.__aexit__(None, None, None)
            except Exception as exc:
                logger.warning("Ignoring error closing Jira MCP transport: %s", exc)

    async def __aenter__(self) -> JiraMcpClient:
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.disconnect()

    def _format_raw_result(self, tool_name: str, arguments: Dict[str, Any], raw_result: Any) -> McpToolResult:
        """Normalize MCP CallToolResult into McpToolResult."""
        output_parts = []
        is_error = getattr(raw_result, "is_error", False)
        content = getattr(raw_result, "content", [])

        for item in content:
            text = getattr(item, "text", "")
            if text:
                output_parts.append(text)

        full_text = "\n".join(output_parts)
        max_chars = MAX_SEARCH_RESULT_CHARS if tool_name == "jira_search" else MAX_TOOL_RESULT_CHARS
        combined_text = full_text[:max_chars]
        # Parse JSON before truncation on valid responses so large payloads are not corrupted.
        parsed_data = parse_json_safely(combined_text if is_error else full_text)

        return McpToolResult(
            tool_name=tool_name,
            arguments=arguments,
            success=not is_error,
            output_text=combined_text,
            data=parsed_data if parsed_data else None,
            error_message=combined_text if is_error else None,
        )

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> McpToolResult:
        """Call an MCP tool with allowlist checks, persistent connection reuse, and safe reconnect."""
        if tool_name not in ENABLED_JIRA_TOOLS:
            return McpToolResult(
                tool_name=tool_name,
                arguments=arguments,
                success=False,
                output_text=f"Tool '{tool_name}' is not in the approved Jira tools list.",
                error_message=f"Disallowed tool: {tool_name}",
            )

        max_attempts = 2 if (tool_name in READ_ONLY_JIRA_TOOLS and self._can_reconnect()) else 1

        for attempt in range(max_attempts):
            try:
                if self._transport is None:
                    await self.connect()
                raw_result = await self._transport.call_tool(tool_name, arguments)
                return self._format_raw_result(tool_name, arguments, raw_result)
            except Exception as exc:
                if _is_connection_error(exc) and self._can_reconnect():
                    logger.warning("Jira MCP transport error on '%s': %s. Resetting session.", tool_name, exc)
                    await self.disconnect()
                    if attempt + 1 < max_attempts:
                        continue
                logger.error("Error executing MCP tool '%s': %s", tool_name, exc)
                return McpToolResult(
                    tool_name=tool_name,
                    arguments=arguments,
                    success=False,
                    output_text="",
                    error_message=str(exc),
                )

        return McpToolResult(
            tool_name=tool_name,
            arguments=arguments,
            success=False,
            output_text="",
            error_message="Unexpected MCP execution failure.",
        )
