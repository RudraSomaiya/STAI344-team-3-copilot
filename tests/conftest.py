"""Shared Pytest Fixtures for Jira Integration Tests.

Provides an offline, deterministic mock MCP transport simulating mcp-atlassian for all 7 allowed tools.
Requires zero live credentials or network access.
"""

from __future__ import annotations

import asyncio
import json
import re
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
        self.fields_as_string: bool = False
        self.simulate_timeout: bool = False
        self.simulate_timeout_once: bool = False
        self.timeout_tool_name: Optional[str] = None
        self.simulate_401: bool = False
        self.simulate_403: bool = False
        self.custom_error: Optional[str] = None
        self.available_transitions: List[Dict[str, Any]] = [
            {"id": "11", "name": "To Do", "to": {"name": "To Do"}},
            {"id": "21", "name": "In Progress", "to": {"name": "In Progress"}},
            {"id": "31", "name": "In Review", "to": {"name": "In Review"}},
            {"id": "41", "name": "Done", "to": {"name": "Done"}},
        ]

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> CallToolResult:
        self.call_history.append((name, arguments))

        if self.simulate_401:
            return CallToolResult(
                content=[TextContent(type="text", text="Client error '401 Unauthorized' for url: https://api.atlassian.com")],
                is_error=True,
            )

        if self.simulate_403:
            return CallToolResult(
                content=[TextContent(type="text", text="Client error '403 Forbidden': user does not have permission to modify issues in project TEST.")],
                is_error=True,
            )

        if self.custom_error:
            return CallToolResult(
                content=[TextContent(type="text", text=self.custom_error)],
                is_error=True,
            )

        # Timeout simulation
        if self.simulate_timeout or (self.simulate_timeout_once and name == self.timeout_tool_name):
            if self.simulate_timeout_once:
                self.simulate_timeout_once = False  # Only time out on first call
            # Simulate write occurring in Jira right before connection timed out
            if name == "jira_create_issue":
                project_key = arguments.get("project_key", "TEST").upper()
                self.issue_counter += 1
                key = f"{project_key}-{self.issue_counter}"
                self.issues[key] = {
                    "key": key,
                    "summary": arguments.get("summary", ""),
                    "description": arguments.get("description"),
                    "assignee": arguments.get("assignee"),
                    "status": {"name": "To Do"},
                    "issuetype": {"name": "Task"},
                    "labels": [],
                    "comments": [],
                }
            raise asyncio.TimeoutError("Connection to mcp-atlassian timed out.")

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

            allowed_update_args = {"issue_key", "fields", "additional_fields", "components", "attachments"}
            extra_args = sorted(set(arguments) - allowed_update_args)
            if extra_args:
                return CallToolResult(
                    content=[TextContent(
                        type="text",
                        text=f"1 validation error for call[update_issue]\n{extra_args[0]}\n  Unexpected keyword argument",
                    )],
                    is_error=True,
                )

            key = arguments.get("issue_key", "")
            issue = self.issues.get(key)
            if not issue:
                return CallToolResult(
                    content=[TextContent(type="text", text=f"Issue {key} does not exist.")],
                    is_error=True,
                )

            raw_fields = arguments.get("fields", {})
            if self.fields_as_string and not isinstance(raw_fields, str):
                return CallToolResult(
                    content=[TextContent(type="text", text="1 validation error for call[update_issue]\nfields\n  Input should be a valid string")],
                    is_error=True,
                )
            if not self.fields_as_string and isinstance(raw_fields, str):
                return CallToolResult(
                    content=[TextContent(type="text", text="1 validation error for call[update_issue]\nfields\n  Input should be a valid dictionary")],
                    is_error=True,
                )

            fields = json.loads(raw_fields) if isinstance(raw_fields, str) else dict(raw_fields)
            # Jira replaces updated fields directly (including the full labels list)
            issue.update(fields)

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

        if name == "jira_search":
            jql = arguments.get("jql", "")
            matched_issues = []
            for issue in self.issues.values():
                # Extract summary from JQL like summary ~ "..."
                match = re.search(r'summary\s*~\s*"([^"]+)"', jql)
                if match:
                    term = match.group(1).lower()
                    if term in issue.get("summary", "").lower():
                        matched_issues.append(issue)
                else:
                    matched_issues.append(issue)

            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps({"issues": matched_issues, "total": len(matched_issues)}))],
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
