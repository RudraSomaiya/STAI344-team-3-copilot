"""Open tickets for a project, in the shape core/actions.py expects (PRD section 7.2):
a list of {"key", "status", "summary", "assignee"}.

JIRA_MODE=real   read them from Jira with Dakshya's snapshot service (backend/jira/snapshot.py)
otherwise        use two fake tickets, so the API runs without Jira
"""
import asyncio
import os
from typing import Any, Dict, List

from backend.jira.client import JiraMcpClient
from backend.jira.config import JiraConfig
from backend.jira.snapshot import get_open_tickets as fetch_snapshot

_STAND_IN: List[Dict[str, Any]] = [
    {"key": "TEST-1", "status": "To Do",
     "summary": "Design the Copilot API endpoints", "assignee": "Dakshya Hegde"},
    {"key": "TEST-2", "status": "In Progress",
     "summary": "Build the review screen", "assignee": "Nishi Kasat"},
]


async def _fetch(project_key: str) -> List[Dict[str, Any]]:
    config = JiraConfig.from_env()
    async with JiraMcpClient(config) as client:
        # raise_on_error: a failed search must fail the meeting, not look like "no open tickets"
        return await fetch_snapshot(project_key, client, config, raise_on_error=True)


def get_open_tickets(project_key: str) -> List[Dict[str, Any]]:
    if os.getenv("JIRA_MODE", "").lower() == "real":
        return asyncio.run(_fetch(project_key))
    return [dict(t) for t in _STAND_IN if t["key"].startswith(f"{project_key}-")]
