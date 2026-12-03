"""Makes calls to the Jira connector match what the real connector accepts.

Found in the first live run: backend/jira/mapper.py sends `labels`, `summary`, `description` and
`assignee` as top-level arguments of jira_update_issue, but the real connector (mcp-atlassian)
only accepts them inside a `fields` object. The offline test mock accepted the wrong shape, so
every test passed while the real connector refused the call.

RealShapeClient sits in front of JiraMcpClient and rewrites that one call. It also keeps the
labels a ticket already has, because Jira replaces the whole list. If the mapper is fixed to send
`fields` itself, this layer passes the call through untouched.
"""
import json
from contextlib import contextmanager
from typing import Any, Dict, Optional

from backend.jira import client as jira_client
from backend.jira.client import McpToolResult, find_first_key

FIELD_KEYS = ("summary", "description", "assignee", "labels")


@contextmanager
def full_tool_output():
    """backend/jira/client.py keeps only the first 4000 characters of every Jira answer, which
    breaks the JSON of longer answers. The limit is lifted while an answer must be read fully."""
    original = jira_client.MAX_TOOL_RESULT_CHARS
    jira_client.MAX_TOOL_RESULT_CHARS = 1_000_000
    try:
        yield
    finally:
        jira_client.MAX_TOOL_RESULT_CHARS = original


class RealShapeClient:
    def __init__(self, inner):
        self.inner = inner

    def __getattr__(self, name):  # connect, disconnect, ... are the inner client's
        return getattr(self.inner, name)

    async def _current_labels(self, issue_key: str) -> Optional[list]:
        with full_tool_output():
            result = await self.inner.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not result.success or result.data is None:
            return None
        labels = find_first_key(result.data, "labels")
        return list(labels) if isinstance(labels, list) else []

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> McpToolResult:
        if (tool_name != "jira_update_issue" or "fields" in arguments
                or not any(key in arguments for key in FIELD_KEYS)):
            return await self.inner.call_tool(tool_name, arguments)

        fields = {key: arguments[key] for key in FIELD_KEYS if key in arguments}
        rest = {key: value for key, value in arguments.items() if key not in FIELD_KEYS}

        if "labels" in fields:
            current = await self._current_labels(arguments["issue_key"])
            if current is None:  # never guess: a wrong list would wipe the labels the ticket has
                return McpToolResult(
                    tool_name=tool_name, arguments=arguments, success=False, output_text="",
                    error_message="Could not read the current labels of the ticket, so nothing was changed.")
            fields["labels"] = current + [l for l in fields["labels"] if l not in current]

        result = await self.inner.call_tool(tool_name, {**rest, "fields": fields})
        if not result.success and "valid string" in (result.error_message or ""):
            # Older connector versions take `fields` as a JSON string.
            result = await self.inner.call_tool(tool_name, {**rest, "fields": json.dumps(fields)})
        return result
