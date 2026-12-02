"""backend/tickets.py reads open tickets with Dakshya's snapshot service (tested in
test_jira_snapshot.py). These tests check the wiring."""
import pytest

from backend import tickets
from backend.jira.client import JiraMcpClient
from backend.jira.config import ProjectNotAllowlistedError
from backend.jira.snapshot import SnapshotError


def issue(key, summary, status="To Do", assignee=None):
    return {"key": key, "summary": summary, "status": {"name": status}, "assignee": assignee,
            "issuetype": {"name": "Task"}, "labels": [], "comments": [], "description": None}


@pytest.fixture
def real_mode(monkeypatch, jira_config, mock_transport):
    monkeypatch.setenv("JIRA_MODE", "real")
    monkeypatch.setattr(tickets.JiraConfig, "from_env", classmethod(lambda cls, env_path=None: jira_config))
    monkeypatch.setattr(tickets, "JiraMcpClient", lambda cfg: JiraMcpClient(cfg, transport=mock_transport))
    return mock_transport


def test_without_jira_mode_two_stand_in_tickets_are_used(monkeypatch):
    monkeypatch.delenv("JIRA_MODE", raising=False)
    assert [t["key"] for t in tickets.get_open_tickets("TEST")] == ["TEST-1", "TEST-2"]
    assert tickets.get_open_tickets("OTHER") == []


def test_real_mode_reads_open_tickets_in_the_shape_the_ai_layer_expects(real_mode):
    real_mode.issues["TEST-1"] = issue("TEST-1", "Design the API", "To Do", "Dakshya Hegde")
    real_mode.issues["TEST-2"] = issue("TEST-2", "Build the UI", "In Progress")
    found = tickets.get_open_tickets("TEST")
    assert found == [
        {"key": "TEST-1", "status": "To Do", "summary": "Design the API", "assignee": "Dakshya Hegde"},
        {"key": "TEST-2", "status": "In Progress", "summary": "Build the UI", "assignee": None},
    ]


def test_real_mode_asks_for_open_tickets_only(real_mode):
    tickets.get_open_tickets("TEST")
    name, arguments = real_mode.call_history[0]
    assert name == "jira_search"
    assert "project = 'TEST'" in arguments["jql"]
    assert "statusCategory != Done" in arguments["jql"]


def test_a_failed_search_is_an_error_not_an_empty_list(real_mode):
    real_mode.custom_error = "Client error '401 Unauthorized'"
    with pytest.raises(SnapshotError):
        tickets.get_open_tickets("TEST")


def test_real_mode_refuses_a_project_that_is_not_allowlisted(real_mode):
    with pytest.raises(ProjectNotAllowlistedError):
        tickets.get_open_tickets("PM")  # graded board: never touched


def long_issue(number):
    return {**issue(f"TEST-{number}", f"Ticket number {number}", "To Do"), "description": "x" * 400}


def test_a_long_search_answer_is_read_completely(real_mode):
    """About 30 tickets are far longer than the 4000 characters the client keeps."""
    for number in range(1, 31):
        real_mode.issues[f"TEST-{number}"] = long_issue(number)
    found = tickets.get_open_tickets("TEST")
    assert [t["key"] for t in found] == [f"TEST-{n}" for n in range(1, 31)]


def test_the_size_limit_is_put_back_after_reading(real_mode):
    from backend.jira import client as jira_client
    before = jira_client.MAX_TOOL_RESULT_CHARS
    tickets.get_open_tickets("TEST")
    assert jira_client.MAX_TOOL_RESULT_CHARS == before


def test_a_project_with_no_open_tickets_gives_an_empty_list(real_mode):
    assert tickets.get_open_tickets("TEST") == []


def test_tickets_that_cannot_be_read_are_an_error_not_an_empty_list(monkeypatch, jira_config):
    """The old behaviour: an unreadable answer looked like 'no open tickets' and caused duplicates."""
    from mcp.types import CallToolResult, TextContent

    class Garbled:
        async def call_tool(self, name, arguments):
            text = '{"issues": [{"key": "TEST-1", "summary": "cut off in the mi'
            return CallToolResult(content=[TextContent(type="text", text=text)], is_error=False)

    monkeypatch.setenv("JIRA_MODE", "real")
    monkeypatch.setattr(tickets.JiraConfig, "from_env", classmethod(lambda cls, env_path=None: jira_config))
    monkeypatch.setattr(tickets, "JiraMcpClient", lambda cfg: JiraMcpClient(cfg, transport=Garbled()))
    with pytest.raises(tickets.TicketFetchError) as info:
        tickets.get_open_tickets("TEST")
    assert "could not be read" in str(info.value)
