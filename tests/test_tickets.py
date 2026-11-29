import pytest
from mcp.types import CallToolResult, TextContent

from backend import tickets
from backend.jira.client import JiraMcpClient
from backend.jira.config import ProjectNotAllowlistedError


def issue(key, summary, status="To Do", assignee=None):
    return {"key": key, "summary": summary, "status": {"name": status}, "assignee": assignee,
            "issuetype": {"name": "Task"}, "labels": [], "comments": [], "description": None}


@pytest.mark.asyncio
async def test_open_tickets_have_the_shape_the_ai_layer_expects(jira_client, mock_transport):
    mock_transport.issues["TEST-1"] = issue("TEST-1", "Design the API", "To Do", "Dakshya Hegde")
    mock_transport.issues["TEST-2"] = issue("TEST-2", "Build the UI", "In Progress")
    found = await tickets.fetch_open_tickets(jira_client, "TEST")
    assert found == [
        {"key": "TEST-1", "status": "To Do", "summary": "Design the API", "assignee": "Dakshya Hegde"},
        {"key": "TEST-2", "status": "In Progress", "summary": "Build the UI", "assignee": None},
    ]


@pytest.mark.asyncio
async def test_query_is_written_in_code_and_asks_for_open_tickets_only(jira_client, mock_transport):
    await tickets.fetch_open_tickets(jira_client, "TEST")
    name, arguments = mock_transport.call_history[0]
    assert name == "jira_search"
    assert 'project = "TEST"' in arguments["jql"]
    assert "statusCategory != Done" in arguments["jql"]


@pytest.mark.asyncio
async def test_empty_project_gives_an_empty_list(jira_client):
    assert await tickets.fetch_open_tickets(jira_client, "TEST") == []


@pytest.mark.asyncio
async def test_failed_search_raises(jira_client, mock_transport):
    mock_transport.custom_error = "Client error '401 Unauthorized'"
    with pytest.raises(tickets.TicketFetchError):
        await tickets.fetch_open_tickets(jira_client, "TEST")


@pytest.mark.asyncio
async def test_unreadable_search_result_raises(jira_config):
    class Garbled:
        async def call_tool(self, name, arguments):
            return CallToolResult(content=[TextContent(type="text", text="not json")], is_error=False)

    with pytest.raises(tickets.TicketFetchError):
        await tickets.fetch_open_tickets(JiraMcpClient(jira_config, transport=Garbled()), "TEST")


def test_without_jira_mode_two_stand_in_tickets_are_used(monkeypatch):
    monkeypatch.delenv("JIRA_MODE", raising=False)
    assert [t["key"] for t in tickets.get_open_tickets("TEST")] == ["TEST-1", "TEST-2"]
    assert tickets.get_open_tickets("OTHER") == []


def test_real_mode_refuses_a_project_that_is_not_allowlisted(monkeypatch):
    monkeypatch.setenv("JIRA_MODE", "real")
    with pytest.raises(ProjectNotAllowlistedError):
        tickets.get_open_tickets("PM")  # graded board: never touched
