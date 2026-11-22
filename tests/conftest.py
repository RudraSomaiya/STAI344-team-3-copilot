"""Shared Pytest Fixtures for Jira Integration Tests.

Provides an offline, deterministic mock MCP transport simulating mcp-atlassian.
Requires zero live credentials or network access.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

import pytest
from mcp.types import CallToolResult, TextContent

from backend.jira.client import JiraMcpClient
from backend.jira.config import JiraConfig
from backend.jira.service import JiraIssueService


class MockMcpTransport:
    """Simulates mcp-atlassian stdio transport in memory."""

    def __init__(self):
        self.issues: Dict[str, Dict[str, Any]] = {}
        self.issue_counter: int = 100
        self.call_history: list[tuple[str, Dict[str, Any]]] = []
        self.fail_create: bool = False
        self.fail_readback: bool = False
        self.mismatch_readback: bool = False
        self.custom_error: Optional[str] = None

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> CallToolResult:
        self.call_history.append((name, arguments))

        if self.custom_error:
            return CallToolResult(
                content=[TextContent(type="text", text=self.custom_error)],
                is_error=True,
            )

        if name == "jira_create_issue":
            if self.fail_create:
                return CallToolResult(
                    content=[TextContent(type="text", text="Jira API Error: Failed to create issue.")],
                    is_error=True,
                )

            project_key = arguments.get("project_key", "TEST").upper()
            self.issue_counter += 1
            key = f"{project_key}-{self.issue_counter}"

            stored_issue = {
                "key": key,
                "summary": arguments.get("summary", ""),
                "description": arguments.get("description"),
                "assignee": arguments.get("assignee"),
                "status": {"name": "To Do"},
                "issuetype": {"name": arguments.get("issue_type", "Task")},
            }
            self.issues[key] = stored_issue

            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps({"key": key, "id": str(self.issue_counter)}))],
                is_error=False,
            )

        if name == "jira_get_issue":
            if self.fail_readback:
                return CallToolResult(
                    content=[TextContent(type="text", text="Jira API Error: Issue not found (404).")],
                    is_error=True,
                )

            issue_key = arguments.get("issue_key", "")
            issue = self.issues.get(issue_key)

            if not issue:
                return CallToolResult(
                    content=[TextContent(type="text", text=f"Issue {issue_key} does not exist.")],
                    is_error=True,
                )

            issue_copy = dict(issue)
            if self.mismatch_readback:
                issue_copy["summary"] = "Completely different corrupted summary"

            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps(issue_copy))],
                is_error=False,
            )

        return CallToolResult(
            content=[TextContent(type="text", text=f"Mock tool '{name}' not implemented.")],
            is_error=True,
        )


@pytest.fixture
def mock_transport() -> MockMcpTransport:
    return MockMcpTransport()


@pytest.fixture
def jira_config() -> JiraConfig:
    return JiraConfig(
        jira_url="https://test-instance.atlassian.net",
        jira_username="test-user@example.com",
        jira_api_token="mock-token-for-testing",
        projects_filter="TEST",
        allowlisted_projects=["TEST"],
    )


@pytest.fixture
def jira_client(jira_config: JiraConfig, mock_transport: MockMcpTransport) -> JiraMcpClient:
    return JiraMcpClient(config=jira_config, transport=mock_transport)


@pytest.fixture
def jira_service(jira_config: JiraConfig, jira_client: JiraMcpClient) -> JiraIssueService:
    return JiraIssueService(config=jira_config, client=jira_client)
