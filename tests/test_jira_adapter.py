"""jira_update_issue as the REAL connector behaves. Dakshya's mock (tests/conftest.py) accepts
`labels`, `summary`... as top-level arguments and merges labels. The real connector rejects those
arguments and replaces the whole list, which is what broke the first live blocker. StrictTransport
copies the real behaviour."""
import json

import pytest
from mcp.types import CallToolResult, TextContent

from backend.jira.client import JiraMcpClient
from backend.jira.service import JiraIssueService
from backend.services.jira_adapter import RealShapeClient
from tests.conftest import MockMcpTransport

ALLOWED = {"issue_key", "fields", "additional_fields", "components", "attachments"}


def reply(text, error=False):
    return CallToolResult(content=[TextContent(type="text", text=text)], is_error=error)


class StrictTransport(MockMcpTransport):
    def __init__(self, fields_as_string=False, garble_get_issue=False):
        super().__init__()
        self.fields_as_string = fields_as_string
        self.garble_get_issue = garble_get_issue
        self.update_calls = []

    async def call_tool(self, name, arguments):
        if name == "jira_get_issue" and self.garble_get_issue:
            return reply('{"key": "TEST-1", "labels": ["urgent", "bl')
        if name != "jira_update_issue":
            return await super().call_tool(name, arguments)

        self.call_history.append((name, arguments))
        self.update_calls.append(arguments)
        extra = sorted(set(arguments) - ALLOWED)
        if extra:  # the exact complaint seen in the first live run
            return reply(f"1 validation error for call[update_issue]\n{extra[0]}\n  Unexpected keyword "
                         f"argument [type=unexpected_keyword_argument]", error=True)
        fields = arguments["fields"]
        if self.fields_as_string != isinstance(fields, str):
            return reply("1 validation error for call[update_issue]\nfields\n  Input should be a valid string"
                         if self.fields_as_string else "fields\n  Input should be a valid dictionary", error=True)
        fields = json.loads(fields) if isinstance(fields, str) else fields
        issue = self.issues[arguments["issue_key"]]
        issue.update(fields)  # Jira replaces a field, a list included
        return reply(json.dumps({"key": arguments["issue_key"], "updated": True}))


def issue(**extra):
    return {"key": "TEST-1", "summary": "Connect backend to database", "status": {"name": "To Do"},
            "issuetype": {"name": "Task"}, "labels": [], "comments": [], "assignee": None,
            "description": None, **extra}


def service(config, transport, adapter=True):
    client = JiraMcpClient(config, transport=transport)
    return JiraIssueService(config, RealShapeClient(client) if adapter else client)


BLOCKER = {"id": "a1", "type": "flag_blocker", "issue_key": "TEST-1", "evidence": "x",
           "blocker": "database credentials are missing"}


@pytest.mark.asyncio
async def test_without_the_adapter_the_real_connector_refuses_the_label(jira_config):
    """The live failure, reproduced."""
    transport = StrictTransport()
    transport.issues["TEST-1"] = issue()
    result = (await service(jira_config, transport, adapter=False).apply_actions([BLOCKER], "TEST", "r"))[0]
    assert result.outcome == "failed"
    assert "Unexpected keyword" in result.error


@pytest.mark.asyncio
async def test_a_blocker_sets_the_label_and_adds_the_comment(jira_config):
    transport = StrictTransport()
    transport.issues["TEST-1"] = issue()
    result = (await service(jira_config, transport).apply_actions([BLOCKER], "TEST", "r"))[0]
    assert result.outcome == "success" and result.verified_readback is True
    assert transport.issues["TEST-1"]["labels"] == ["blocked"]
    assert transport.update_calls[0]["fields"] == {"labels": ["blocked"]}
    assert any("Blocked: database credentials are missing" in str(c) for c in transport.issues["TEST-1"]["comments"])


@pytest.mark.asyncio
async def test_labels_the_ticket_already_has_are_kept(jira_config):
    transport = StrictTransport()
    transport.issues["TEST-1"] = issue(labels=["urgent", "backend"])
    result = (await service(jira_config, transport).apply_actions([BLOCKER], "TEST", "r"))[0]
    assert result.outcome == "success"
    assert transport.issues["TEST-1"]["labels"] == ["urgent", "backend", "blocked"]


@pytest.mark.asyncio
async def test_an_unreadable_label_list_never_wipes_the_labels(jira_config):
    transport = StrictTransport(garble_get_issue=True)
    transport.issues["TEST-1"] = issue(labels=["urgent"])
    result = (await service(jira_config, transport).apply_actions([BLOCKER], "TEST", "r"))[0]
    assert result.outcome == "failed"
    assert "current labels" in result.error
    assert transport.issues["TEST-1"]["labels"] == ["urgent"]
    assert transport.update_calls == []


@pytest.mark.asyncio
async def test_an_update_action_moves_its_fields_into_fields(jira_config):
    transport = StrictTransport()
    transport.issues["TEST-1"] = issue()
    action = {"id": "a2", "type": "update", "issue_key": "TEST-1", "evidence": "x",
              "summary": "Connect the backend to SQLite", "description": "Use Dakshya's layer"}
    result = (await service(jira_config, transport).apply_actions([action], "TEST", "r"))[0]
    assert result.outcome == "success", result.error
    assert transport.update_calls[0]["fields"] == {"summary": "Connect the backend to SQLite",
                                                   "description": "Use Dakshya's layer"}
    assert transport.issues["TEST-1"]["summary"] == "Connect the backend to SQLite"


@pytest.mark.asyncio
async def test_older_connectors_that_want_fields_as_text_still_work(jira_config):
    transport = StrictTransport(fields_as_string=True)
    transport.issues["TEST-1"] = issue()
    result = (await service(jira_config, transport).apply_actions([BLOCKER], "TEST", "r"))[0]
    assert result.outcome == "success"
    assert isinstance(transport.update_calls[-1]["fields"], str)


@pytest.mark.asyncio
async def test_other_calls_and_calls_already_in_the_right_shape_are_untouched(jira_config):
    transport = StrictTransport()
    transport.issues["TEST-1"] = issue()
    client = RealShapeClient(JiraMcpClient(jira_config, transport=transport))
    await client.call_tool("jira_get_issue", {"issue_key": "TEST-1"})
    result = await client.call_tool("jira_update_issue", {"issue_key": "TEST-1", "fields": {"labels": ["x"]}})
    assert result.success
    assert transport.call_history[0] == ("jira_get_issue", {"issue_key": "TEST-1"})
    assert transport.update_calls == [{"issue_key": "TEST-1", "fields": {"labels": ["x"]}}]
