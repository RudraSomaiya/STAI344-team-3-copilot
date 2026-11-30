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
