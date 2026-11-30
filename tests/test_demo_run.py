"""The live demo run, tested offline: fake AI (the built-in mock) and Dakshya's mock of Jira."""
import shutil

import pytest
from fastapi.testclient import TestClient

from backend import demo_run
from backend.db.result_store import SqliteActionResultStore
from backend.jira.service import JiraIssueService
from backend.main import app
from backend.services.jira_gateway import get_jira_service
from tests.api_helpers import fresh_db  # noqa: F401


@pytest.fixture
def wired(fresh_db, jira_config, jira_client, mock_transport):
    mock_transport.issues["TEST-1"] = {
        "key": "TEST-1", "summary": "Design the Copilot API endpoints", "status": {"name": "To Do"},
        "issuetype": {"name": "Task"}, "labels": [], "comments": [], "assignee": None, "description": None}
    service = JiraIssueService(jira_config, jira_client, result_store=SqliteActionResultStore())
    app.dependency_overrides[get_jira_service] = lambda: service
    yield mock_transport
    app.dependency_overrides.clear()


def writes(transport):
    return [n for n, _ in transport.call_history if n in ("jira_create_issue", "jira_transition_issue")]


def test_the_run_writes_to_jira_and_prints_the_tickets(wired):
    said = []
    with TestClient(app) as client:
        code = demo_run.run_demo(client, demo_run.SAMPLE, assume_yes=True, say=said.append)
    text = "\n".join(said)
    assert code == 0
    assert "proposed 2 action(s)" in text and "from the notes:" in text
    assert "dropped by the checks" in text
    assert text.count("OK ") == 2 and "read back: yes" in text
    assert "2 written, 0 failed" in text
    assert wired.issues["TEST-1"]["status"] == {"name": "In Progress"}


def test_saying_no_writes_nothing_to_jira(wired):
    said = []
    with TestClient(app) as client:
        code = demo_run.run_demo(client, demo_run.SAMPLE, say=said.append, ask=lambda _: "no")
    assert code == 0
    assert writes(wired) == []
    assert any("Nothing was written to Jira" in line for line in said)


def test_a_failed_ai_run_points_to_the_check(wired, monkeypatch):
    def broken(**kwargs):
        raise RuntimeError("all models failed")
    monkeypatch.setattr("backend.services.meeting_processor.analyze", broken)
    said = []
    with TestClient(app) as client:
        code = demo_run.run_demo(client, demo_run.SAMPLE, assume_yes=True, say=said.append)
    assert code == 1
    assert any("verify_ai --live" in line for line in said)
    assert writes(wired) == []


def test_a_failed_write_is_reported_not_hidden(wired):
    wired.fail_create = True
    said = []
    with TestClient(app) as client:
        code = demo_run.run_demo(client, demo_run.SAMPLE, assume_yes=True, say=said.append)
    assert code == 1
    assert any(line.strip().startswith("FAILED") for line in said)
    assert any("1 written, 1 failed" in line for line in said)


def test_preflight_names_what_is_missing(monkeypatch):
    from backend.jira.config import JiraConfig
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(JiraConfig, "from_env", classmethod(lambda cls, env_path=None: JiraConfig()))
    monkeypatch.setattr(shutil, "which", lambda name: None)
    said = []
    assert demo_run.preflight(said.append) is False
    text = "\n".join(said)
    assert "GROQ_API_KEY" in text and "JIRA_API_TOKEN" in text
    assert "setup_env" in text and "pip install uv" in text


def test_explain_gives_a_next_step():
    assert "JIRA_API_TOKEN" in demo_run.explain(RuntimeError("Client error '401 Unauthorized'"))
    assert "pip install uv" in demo_run.explain(FileNotFoundError("uvx"))


def test_explain_looks_inside_an_exception_group():
    text = demo_run.explain(ExceptionGroup("unhandled errors in a TaskGroup", [RuntimeError("connect failed")]))
    assert "connect failed" in text and "uvx mcp-atlassian" in text
