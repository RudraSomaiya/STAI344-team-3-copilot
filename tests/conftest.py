"""Shared Pytest Fixtures for Jira Integration Tests.

Provides an offline, deterministic mock MCP transport simulating mcp-atlassian.
Requires zero live credentials or network access.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import pytest
from mcp.types import CallToolResult, TextContent

from backend.jira.client import JiraMcpClient
from backend.jira.config import JiraConfig
from backend.jira.service import JiraIssueService


class MockMcpTransport:
    """Simulates mcp-atlassian stdio transport in memory for all 7 allowed Jira tools."""

    def __init__(self):
        self.issues: Dict[str, Dict[str, Any]] = {}
        self.issue_counter: int = 100
        self.call_history: List[tuple[str, Dict[str, Any]]] = []
        self.fail_create: bool = False
        self.fail_update: bool = False
        self.fail_transition: bool = False
        self.fail_comment: bool = False
        self.fail_readback: bool = False
        self.mismatch_readback: bool = False
        self.custom_error: Optional[str] = None
        self.available_transitions: List[Dict[str, Any]] = [
            {"id": "11", "name": "To Do", "to": {"name": "To Do"}},
            {"id": "21", "name": "In Progress", "to": {"name": "In Progress"}},
            {"id": "31", "name": "In Review", "to": {"name": "In Review"}},
            {"id": "41", "name": "Done", "to": {"name": "Done"}},
        ]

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
                "labels": list(arguments.get("labels", [])),
                "comments": [],
            }
            self.issues[key] = stored_issue

            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps({"key": key, "id": str(self.issue_counter)}))],
                is_error=False,
            )

        if name == "jira_update_issue":
            if self.fail_update:
                return CallToolResult(
                    content=[TextContent(type="text", text="Jira API Error: Update failed.")],
                    is_error=True,
                )

            key = arguments.get("issue_key", "")
            issue = self.issues.get(key)
            if not issue:
                return CallToolResult(
                    content=[TextContent(type="text", text=f"Issue {key} does not exist.")],
                    is_error=True,
                )

            if "summary" in arguments:
                issue["summary"] = arguments["summary"]
            if "description" in arguments:
                issue["description"] = arguments["description"]
            if "assignee" in arguments:
                issue["assignee"] = arguments["assignee"]
            if "labels" in arguments:
                current_labels = set(issue.get("labels", []))
                current_labels.update(arguments["labels"])
                issue["labels"] = list(current_labels)

            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps({"key": key, "updated": True}))],
                is_error=False,
            )

        if name == "jira_get_transitions":
            key = arguments.get("issue_key", "")
            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps({"transitions": self.available_transitions}))],
                is_error=False,
            )

        if name == "jira_transition_issue":
            if self.fail_transition:
                return CallToolResult(
                    content=[TextContent(type="text", text="Jira API Error: Transition failed.")],
                    is_error=True,
                )

            key = arguments.get("issue_key", "")
            trans_id = str(arguments.get("transition_id", ""))
            issue = self.issues.get(key)
            if not issue:
                return CallToolResult(
                    content=[TextContent(type="text", text=f"Issue {key} not found.")],
                    is_error=True,
                )

            matched = next((t for t in self.available_transitions if str(t["id"]) == trans_id), None)
            if matched:
                issue["status"] = {"name": matched["name"]}

            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps({"key": key, "transitioned": True}))],
                is_error=False,
            )

        if name == "jira_add_comment":
            if self.fail_comment:
                return CallToolResult(
                    content=[TextContent(type="text", text="Jira API Error: Comment failed.")],
                    is_error=True,
                )

            key = arguments.get("issue_key", "")
            comment = arguments.get("comment", "")
            issue = self.issues.get(key)
            if not issue:
                return CallToolResult(
                    content=[TextContent(type="text", text=f"Issue {key} not found.")],
                    is_error=True,
                )

            issue.setdefault("comments", []).append(comment)
            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps({"key": key, "comment_id": "123"}))],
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
        roster_mapping={
            "Nishi Kasat": "712020:nishi-account-id",
            "Dakshya Hegde": "712020:dakshya-account-id",
            "Rudra Somaiya": "712020:rudra-account-id",
            "Arya": "712020:arya-account-id",
        },
    )


@pytest.fixture
def jira_client(jira_config: JiraConfig, mock_transport: MockMcpTransport) -> JiraMcpClient:
    return JiraMcpClient(config=jira_config, transport=mock_transport)


@pytest.fixture
def jira_service(jira_config: JiraConfig, jira_client: JiraMcpClient) -> JiraIssueService:
    return JiraIssueService(config=jira_config, client=jira_client)
