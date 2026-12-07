"""Jira MCP Client Wrapper.

Manages the lifecycle of the community `mcp-atlassian` server via stdio using uvx.
Enforces that only the 7 approved Jira tools are exposed. No delete tools are ever enabled.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable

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


class JiraMcpClient:
    """Manages communication with the mcp-atlassian server."""

    def __init__(self, config: JiraConfig, transport: Optional[McpTransportClient] = None):
        self.config = config
        self._transport = transport
        self._client_context: Optional[Any] = None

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
        """Establish connection to the live MCP server if transport is not pre-configured."""
        if self._transport is not None:
            return
        params = self.get_server_parameters()
        self._client_context = Client(params)
        self._transport = await self._client_context.__aenter__()

    async def disconnect(self) -> None:
        """Gracefully disconnect from the MCP server."""
        if self._client_context:
            await self._client_context.__aexit__(None, None, None)
            self._client_context = None
            self._transport = None

    async def __aenter__(self) -> JiraMcpClient:
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.disconnect()

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> McpToolResult:
        """Call an MCP tool with tool allowlist validation and result normalization."""
        if tool_name not in ENABLED_JIRA_TOOLS:
            return McpToolResult(
                tool_name=tool_name,
                arguments=arguments,
                success=False,
                output_text=f"Tool '{tool_name}' is not in the approved Jira tools list.",
                error_message=f"Disallowed tool: {tool_name}",
            )

        if self._transport is None:
            await self.connect()

        try:
            raw_result = await self._transport.call_tool(tool_name, arguments)
            
            # Format text output from MCP Content list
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
        except Exception as exc:
            logger.error("Error executing MCP tool '%s': %s", tool_name, exc)
            return McpToolResult(
                tool_name=tool_name,
                arguments=arguments,
                success=False,
                output_text="",
                error_message=str(exc),
            )
