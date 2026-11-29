"""Open tickets for a project, in the shape core/actions.py expects (PRD section 7.2):
a list of {"key", "status", "summary", "assignee"}.

JIRA_MODE=real   read them from Jira through Dakshya's MCP client (JQL written here, in code)
otherwise        use two fake tickets, so the API runs without Jira
"""
import asyncio
import os
from typing import Any, Dict, List

from backend.jira.client import JiraMcpClient, find_first_key
from backend.jira.config import JiraConfig

_STAND_IN: List[Dict[str, Any]] = [
    {"key": "TEST-1", "status": "To Do",
     "summary": "Design the Copilot API endpoints", "assignee": "Dakshya Hegde"},
    {"key": "TEST-2", "status": "In Progress",
     "summary": "Build the review screen", "assignee": "Nishi Kasat"},
]


class TicketFetchError(Exception):
    pass


def _name(value: Any):
    """Status or assignee as plain text: Jira gives either a string or an object."""
    if isinstance(value, dict):
        return value.get("name") or value.get("display_name") or value.get("displayName")
    return str(value) if value else None


def _normalize(issue: Dict[str, Any]) -> Dict[str, Any]:
    fields = issue.get("fields") if isinstance(issue.get("fields"), dict) else {}
    return {
        "key": issue["key"],
        "status": _name(issue.get("status") or fields.get("status")) or "To Do",
        "summary": issue.get("summary") or fields.get("summary") or "",
        "assignee": _name(issue.get("assignee") or fields.get("assignee")),
    }


async def fetch_open_tickets(client: JiraMcpClient, project_key: str) -> List[Dict[str, Any]]:
    jql = f'project = "{project_key}" AND statusCategory != Done ORDER BY created DESC'
    result = await client.call_tool("jira_search", {"jql": jql})
    if not result.success:
        raise TicketFetchError("jira_search failed")
    issues = find_first_key(result.data, "issues")
    if not isinstance(issues, list):
        # The client cuts tool output at 4000 characters, which breaks the JSON of a long list.
        raise TicketFetchError("could not read the search result")
    return [_normalize(i) for i in issues if isinstance(i, dict) and i.get("key")]


async def _fetch(project_key: str) -> List[Dict[str, Any]]:
    config = JiraConfig.from_env()
    config.assert_project_allowed(project_key)
    async with JiraMcpClient(config) as client:
        return await fetch_open_tickets(client, project_key)


def get_open_tickets(project_key: str) -> List[Dict[str, Any]]:
    if os.getenv("JIRA_MODE", "").lower() == "real":
        return asyncio.run(_fetch(project_key))
    return [dict(t) for t in _STAND_IN if t["key"].startswith(f"{project_key}-")]
