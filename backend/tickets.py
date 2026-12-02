"""Open tickets for a project, in the shape core/actions.py expects (PRD section 7.2):
a list of {"key", "status", "summary", "assignee"}.

JIRA_MODE=real   read them from Jira with Dakshya's snapshot service (backend/jira/snapshot.py)
otherwise        use two fake tickets, so the API runs without Jira
"""
import asyncio
import os
from contextlib import contextmanager
from typing import Any, Dict, List

from backend.jira import client as jira_client
from backend.jira.client import JiraMcpClient
from backend.jira.config import JiraConfig
from backend.jira.snapshot import get_open_tickets as fetch_snapshot

_STAND_IN: List[Dict[str, Any]] = [
    {"key": "TEST-1", "status": "To Do",
     "summary": "Design the Copilot API endpoints", "assignee": "Dakshya Hegde"},
    {"key": "TEST-2", "status": "In Progress",
     "summary": "Build the review screen", "assignee": "Nishi Kasat"},
]


class TicketFetchError(Exception):
    pass


@contextmanager
def _full_tool_output():
    """backend/jira/client.py cuts every tool answer at 4000 characters. A search that returns a
    handful of tickets is longer than that, the JSON breaks, and the list used to come back empty.
    The cap is lifted while the tickets are read."""
    original = jira_client.MAX_TOOL_RESULT_CHARS
    jira_client.MAX_TOOL_RESULT_CHARS = 1_000_000
    try:
        yield
    finally:
        jira_client.MAX_TOOL_RESULT_CHARS = original


async def fetch_open_tickets(client: JiraMcpClient, project_key: str, config: JiraConfig) -> List[Dict[str, Any]]:
    """Open tickets of a project. An empty list is only returned when Jira really has none."""
    with _full_tool_output():
        # raise_on_error: a failed search must fail the meeting, not look like "no open tickets"
        found = await fetch_snapshot(project_key, client, config, raise_on_error=True)
        if found:
            return found
        # Empty: check that Jira really has no open tickets and we did not just fail to read the answer.
        probe = await client.call_tool("jira_search", {
            "jql": f"project = '{project_key.strip().upper()}' AND statusCategory != Done", "limit": 1})
    answer = (probe.output_text or "") if probe.success else ""
    if '"key"' in answer:
        raise TicketFetchError(
            f"Jira has open tickets in {project_key}, but the answer could not be read "
            f"({len(answer)} characters).")
    return []


async def _fetch(project_key: str) -> List[Dict[str, Any]]:
    config = JiraConfig.from_env()
    async with JiraMcpClient(config) as client:
        return await fetch_open_tickets(client, project_key, config)


def get_open_tickets(project_key: str) -> List[Dict[str, Any]]:
    if os.getenv("JIRA_MODE", "").lower() == "real":
        return asyncio.run(_fetch(project_key))
    return [dict(t) for t in _STAND_IN if t["key"].startswith(f"{project_key}-")]
