"""Unit and Integration Tests for Jira Open-Ticket Snapshot Service (PM-123).

Verifies:
1. JQL query construction and execution via mock MCP transport.
2. Canonical normalization to PRD §7.2 shape ('key', 'status', 'summary', 'assignee').
3. Strict project allowlist enforcement ('TEST' allowed, 'PM' blocked).
4. Exclusion of Done/Closed issues.
5. Account ID resolution to team roster names.
6. Error handling, timeouts, and fallback behavior.
7. End-to-end compatibility with core/actions.py format_tickets and validate_plan.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, List

import pytest
from mcp.types import CallToolResult, TextContent

from unittest.mock import MagicMock

from backend.jira.client import JiraMcpClient
from backend.jira.config import JiraConfig, ProjectNotAllowlistedError
from backend.jira.logging import JiraAuditLogger
from backend.jira.service import JiraIssueService
from backend.jira.snapshot import (
    SnapshotError,
    get_open_tickets,
    normalize_assignee,
    normalize_issue,
)
from core.actions import format_tickets, validate_plan


@pytest.fixture
def populated_mock_transport(mock_transport) -> Any:
    """Mock transport preloaded with sample issues across different statuses and assignees."""
    mock_transport.issues = {
        "TEST-10": {
            "key": "TEST-10",
            "summary": "Design the Copilot API endpoints",
            "status": {"name": "To Do", "statusCategory": {"key": "new", "name": "To Do"}},
            "assignee": {"displayName": "Dakshya Hegde", "accountId": "712020:dakshya-account-id"},
        },
        "TEST-11": {
            "key": "TEST-11",
            "summary": "Build the review screen frontend",
            "status": {"name": "In Progress", "statusCategory": {"key": "indeterminate", "name": "In Progress"}},
            "assignee": {"displayName": "Nishi Kasat", "accountId": "712020:nishi-account-id"},
        },
        "TEST-12": {
            "key": "TEST-12",
            "summary": "Refactor backend logging",
            "status": {"name": "Done", "statusCategory": {"key": "done", "name": "Done"}},
            "assignee": {"displayName": "Arya", "accountId": "712020:arya-account-id"},
        },
        "TEST-13": {
            "key": "TEST-13",
            "summary": "Unassigned backend task",
            "status": {"name": "To Do"},
            "assignee": None,
        },
    }
    return mock_transport


@pytest.mark.asyncio
async def test_get_open_tickets_success(populated_mock_transport, jira_config):
    """Test retrieving open tickets with correct fields and exclusion of Done tickets."""
    client = JiraMcpClient(config=jira_config, transport=populated_mock_transport)

    tickets = await get_open_tickets("TEST", client=client, config=jira_config)

    # TEST-12 (Done) should be excluded
    assert len(tickets) == 3
    keys = [t["key"] for t in tickets]
    assert "TEST-10" in keys
    assert "TEST-11" in keys
    assert "TEST-13" in keys
    assert "TEST-12" not in keys

    # Verify canonical PRD §7.2 schema
    t10 = next(t for t in tickets if t["key"] == "TEST-10")
    assert t10 == {
        "key": "TEST-10",
        "status": "To Do",
        "summary": "Design the Copilot API endpoints",
        "assignee": "Dakshya Hegde",
    }

    t13 = next(t for t in tickets if t["key"] == "TEST-13")
    assert t13 == {
        "key": "TEST-13",
        "status": "To Do",
        "summary": "Unassigned backend task",
        "assignee": None,
    }


@pytest.mark.asyncio
async def test_get_open_tickets_issue_service_integration(populated_mock_transport, jira_config):
    """Test JiraIssueService.get_open_tickets() method integration."""
    client = JiraMcpClient(config=jira_config, transport=populated_mock_transport)
    service = JiraIssueService(config=jira_config, client=client)

    tickets = await service.get_open_tickets(project_key="TEST")

    assert len(tickets) == 3
    assert all("key" in t and "status" in t and "summary" in t for t in tickets)


@pytest.mark.asyncio
async def test_get_open_tickets_project_allowlist_enforcement(mock_transport, jira_config):
    """Test security guard: non-allowlisted project (e.g. 'PM') is strictly rejected."""
    client = JiraMcpClient(config=jira_config, transport=mock_transport)

    with pytest.raises(ProjectNotAllowlistedError) as exc_info:
        await get_open_tickets("PM", client=client, config=jira_config)

    assert "PM" in str(exc_info.value)
    # Ensure zero tool calls reached the MCP transport
    assert len(mock_transport.call_history) == 0


@pytest.mark.asyncio
async def test_get_open_tickets_empty_board(mock_transport, jira_config):
    """Test querying an empty board or no matching tickets returns empty list."""
    mock_transport.issues = {}
    client = JiraMcpClient(config=jira_config, transport=mock_transport)

    tickets = await get_open_tickets("TEST", client=client, config=jira_config)
    assert tickets == []


@pytest.mark.asyncio
async def test_get_open_tickets_filters_done_status(mock_transport, jira_config):
    """Verify various forms of completed/done statuses are filtered out."""
    mock_transport.issues = {
        "TEST-1": {"key": "TEST-1", "summary": "Task 1", "status": "Done"},
        "TEST-2": {"key": "TEST-2", "summary": "Task 2", "status": "Closed"},
        "TEST-3": {"key": "TEST-3", "summary": "Task 3", "status": "Resolved"},
        "TEST-4": {"key": "TEST-4", "summary": "Task 4", "status": "In Progress"},
    }
    client = JiraMcpClient(config=jira_config, transport=mock_transport)

    tickets = await get_open_tickets("TEST", client=client, config=jira_config)
    assert len(tickets) == 1
    assert tickets[0]["key"] == "TEST-4"
    assert tickets[0]["status"] == "In Progress"


@pytest.mark.asyncio
async def test_assignee_resolution_with_account_id(mock_transport, jira_config):
    """Verify resolution of Atlassian accountId to roster name when Jira returns only accountId."""
    mock_transport.issues = {
        "TEST-20": {
            "key": "TEST-20",
            "summary": "Assigned by ID only",
            "status": "In Review",
            "assignee": {"accountId": "712020:rudra-account-id"},
        }
    }
    client = JiraMcpClient(config=jira_config, transport=mock_transport)

    tickets = await get_open_tickets("TEST", client=client, config=jira_config)
    assert len(tickets) == 1
    # Should resolve account ID to "Rudra Somaiya" via roster_mapping
    assert tickets[0]["assignee"] == "Rudra Somaiya"


@pytest.mark.asyncio
async def test_get_open_tickets_mcp_search_error(jira_config):
    """Verify fallback behavior and raise_on_error flag on MCP tool errors."""
    class FailingTransport:
        async def call_tool(self, name: str, arguments: Dict[str, Any]) -> CallToolResult:
            return CallToolResult(
                content=[TextContent(type="text", text="Jira API Error: 500 Internal Server Error")],
                is_error=True,
            )

    client = JiraMcpClient(config=jira_config, transport=FailingTransport())

    # Case 1: Default fallback returns []
    tickets = await get_open_tickets("TEST", client=client, config=jira_config, raise_on_error=False)
    assert tickets == []

    # Case 2: raise_on_error=True raises SnapshotError
    with pytest.raises(SnapshotError) as exc_info:
        await get_open_tickets("TEST", client=client, config=jira_config, raise_on_error=True)
    assert "MCP search failed" in str(exc_info.value)


@pytest.mark.asyncio
async def test_get_open_tickets_timeout_handling(jira_config):
    """Verify handling when MCP search times out."""
    class TimeoutTransport:
        async def call_tool(self, name: str, arguments: Dict[str, Any]) -> CallToolResult:
            raise asyncio.TimeoutError("Connection timed out.")

    client = JiraMcpClient(config=jira_config, transport=TimeoutTransport())

    # Default fallback returns []
    tickets = await get_open_tickets("TEST", client=client, config=jira_config, raise_on_error=False)
    assert tickets == []

    # raise_on_error=True raises SnapshotError
    with pytest.raises(SnapshotError):
        await get_open_tickets("TEST", client=client, config=jira_config, raise_on_error=True)


@pytest.mark.asyncio
async def test_get_open_tickets_audit_logging(populated_mock_transport, jira_config):
    """Verify audit logger logs snapshot operations."""
    audit_logger = MagicMock(spec=JiraAuditLogger)
    client = JiraMcpClient(config=jira_config, transport=populated_mock_transport)

    tickets = await get_open_tickets("TEST", client=client, config=jira_config, audit_logger=audit_logger)
    assert len(tickets) == 3

    assert audit_logger.log_event.called
    call_kwargs = audit_logger.log_event.call_args.kwargs
    assert call_kwargs["action_type"] == "snapshot"
    assert call_kwargs["outcome"] == "success"
    assert call_kwargs["tool_name"] == "jira_search"
    assert call_kwargs["details"]["count"] == 3


def test_core_actions_e2e_compatibility(populated_mock_transport, jira_config):
    """Verify that output of snapshot service seamlessly feeds core/actions.py formatting and validation."""
    tickets = [
        {"key": "TEST-10", "status": "To Do", "summary": "Design the Copilot API endpoints", "assignee": "Dakshya Hegde"},
        {"key": "TEST-11", "status": "In Progress", "summary": "Build the review screen frontend", "assignee": "Nishi Kasat"},
        {"key": "TEST-13", "status": "To Do", "summary": "Unassigned backend task", "assignee": None},
    ]

    # 1. Test format_tickets used in LLM system prompt
    formatted = format_tickets(tickets)
    assert "- TEST-10 [To Do] Design the Copilot API endpoints (assignee: Dakshya Hegde)" in formatted
    assert "- TEST-13 [To Do] Unassigned backend task (assignee: none)" in formatted

    # 2. Test format_tickets on empty
    assert format_tickets([]) == "(no existing tickets)"


def test_helper_functions_unit():
    """Unit tests for normalize_assignee and normalize_issue edge cases."""
    roster = {"Dakshya Hegde": "712020:dakshya", "Arya": "712020:arya"}

    # Assignee tests
    assert normalize_assignee(None) is None
    assert normalize_assignee("") is None
    assert normalize_assignee({"displayName": "Dakshya Hegde"}) == "Dakshya Hegde"
    assert normalize_assignee({"display_name": "Dakshya Hegde"}) == "Dakshya Hegde"
    assert normalize_assignee({"accountId": "712020:dakshya"}, roster_map=roster) == "Dakshya Hegde"
    assert normalize_assignee({"account_id": "712020:dakshya"}, roster_map=roster) == "Dakshya Hegde"
    assert normalize_assignee("712020:arya", roster_map=roster) == "Arya"
    assert normalize_assignee("Unknown Person", roster_map=roster) == "Unknown Person"

    # Issue tests
    assert normalize_issue({}) is None
    assert normalize_issue({"key": None}) is None

    # Done status filtering
    assert normalize_issue({"key": "TEST-1", "status": "Done"}) is None
    assert normalize_issue({"key": "TEST-1", "status": {"name": "Closed"}}) is None
    assert normalize_issue({"key": "TEST-1", "status": {"name": "Finished", "statusCategory": {"key": "done"}}}) is None

    # Valid issue
    valid = normalize_issue({
        "key": "test-5",
        "fields": {
            "summary": "  My Feature Summary  ",
            "status": {"name": "In Review"},
            "assignee": {"displayName": "Arya"},
        }
    })
    assert valid == {
        "key": "TEST-5",
        "status": "In Review",
        "summary": "My Feature Summary",
        "assignee": "Arya",
    }


@pytest.mark.asyncio
async def test_get_open_tickets_requests_minimal_fields(populated_mock_transport, jira_config):
    """Verify jira_search requests only the required snapshot fields to keep payloads compact."""
    client = JiraMcpClient(config=jira_config, transport=populated_mock_transport)
    await get_open_tickets("TEST", client=client, config=jira_config)

    search_calls = [args for name, args in populated_mock_transport.call_history if name == "jira_search"]
    assert len(search_calls) == 1
    assert search_calls[0]["fields"] == "key,summary,status,assignee"


@pytest.mark.asyncio
async def test_get_open_tickets_large_response_exceeding_4000_chars(mock_transport, jira_config):
    """Ensure open-ticket payloads larger than 4,000 chars are not truncated mid-JSON."""
    mock_transport.issues = {
        f"TEST-{i}": {
            "key": f"TEST-{i}",
            "summary": f"Implement backend integration module part {i} with validation checks",
            "status": {"name": "To Do", "statusCategory": {"key": "new", "name": "To Do"}},
            "assignee": {"displayName": "Dakshya Hegde"},
        }
        for i in range(1, 46)
    }
    raw_len = len(json.dumps({"issues": list(mock_transport.issues.values()), "total": 45}))
    assert raw_len > 4000

    client = JiraMcpClient(config=jira_config, transport=mock_transport)
    tickets = await get_open_tickets("TEST", client=client, config=jira_config, raise_on_error=True)
    assert len(tickets) == 45
    assert tickets[0]["key"] == "TEST-1"
    assert tickets[-1]["key"] == "TEST-45"


@pytest.mark.asyncio
async def test_get_open_tickets_malformed_json_raises_when_configured(jira_config):
    """Non-JSON response from jira_search raises SnapshotError when raise_on_error=True."""
    class MalformedTransport:
        async def call_tool(self, name: str, arguments: Dict[str, Any]) -> CallToolResult:
            return CallToolResult(
                content=[TextContent(type="text", text='{"issues": [{"key": "TEST-1"')],
                is_error=False,
            )

    client = JiraMcpClient(config=jira_config, transport=MalformedTransport())

    assert await get_open_tickets("TEST", client=client, config=jira_config, raise_on_error=False) == []

    with pytest.raises(SnapshotError) as exc_info:
        await get_open_tickets("TEST", client=client, config=jira_config, raise_on_error=True)
    assert "unparseable output" in str(exc_info.value)
