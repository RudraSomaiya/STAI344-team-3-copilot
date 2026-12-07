"""Unit Tests for Jira Field Mapping (PM-92).

Verifies:
1. Field mapping for all 4 action types: create, update, transition, flag_blocker.
2. Team roster name to Jira accountId resolution (including first-name matching).
3. Parameter omission for unassigned issues.
4. Strict enforcement of project allowlist (TEST only, PM blocked).
5. Explicit rejection of future-scope fields (due_date, priority, dependencies).
6. Multi-action execution and read-back verification via JiraIssueService.
"""

import pytest

from backend.jira.config import JiraConfig, ProjectNotAllowlistedError
from backend.jira.mapper import FieldMappingError, JiraFieldMapper
from backend.jira.service import JiraIssueService
from core.actions import Action


@pytest.fixture
def mapper(jira_config: JiraConfig) -> JiraFieldMapper:
    return JiraFieldMapper(config=jira_config)


def test_map_create_with_assignee(mapper: JiraFieldMapper):
    """Test mapping a create action with a valid roster assignee."""
    action = {
        "type": "create",
        "summary": "Design review screen",
        "description": "Figma layout implementation",
        "assignee": "Dakshya Hegde",
    }
    plan = mapper.map_create(action, project_key="TEST")

    assert plan.action_type == "create"
    assert len(plan.tool_calls) == 1
    call = plan.tool_calls[0]
    assert call.tool_name == "jira_create_issue"
    assert call.arguments["project_key"] == "TEST"
    assert call.arguments["summary"] == "Design review screen"
    assert call.arguments["description"] == "Figma layout implementation"
    assert call.arguments["issue_type"] == "Task"
    assert call.arguments["assignee"] == "712020:dakshya-account-id"


def test_map_create_unassigned_omits_parameter(mapper: JiraFieldMapper):
    """Verify unassigned create actions completely OMIT the assignee key."""
    action = {
        "type": "create",
        "summary": "Create unassigned task",
        "assignee": None,
    }
    plan = mapper.map_create(action, project_key="TEST")

    call = plan.tool_calls[0]
    assert "assignee" not in call.arguments


def test_map_create_first_name_resolution(mapper: JiraFieldMapper):
    """Verify first-name lookup resolves to full roster account ID."""
    action = {
        "type": "create",
        "summary": "Setup frontend components",
        "assignee": "Nishi",
    }
    plan = mapper.map_create(action, project_key="TEST")
    assert plan.tool_calls[0].arguments["assignee"] == "712020:nishi-account-id"


def test_map_create_unknown_assignee_raises_error(mapper: JiraFieldMapper):
    """Assignee outside the roster must raise FieldMappingError."""
    action = {
        "type": "create",
        "summary": "Task for unknown person",
        "assignee": "NonExistent Person",
    }
    with pytest.raises(FieldMappingError) as exc_info:
        mapper.map_create(action, project_key="TEST")
    assert "not recognized on the team roster" in str(exc_info.value)


def test_map_create_empty_summary_raises_error(mapper: JiraFieldMapper):
    """Missing or empty summary raises FieldMappingError."""
    action = {"type": "create", "summary": "   "}
    with pytest.raises(FieldMappingError) as exc_info:
        mapper.map_create(action, project_key="TEST")
    assert "summary cannot be empty" in str(exc_info.value).lower()


def test_map_create_unallowlisted_project_raises_error(mapper: JiraFieldMapper):
    """Creating issue in non-allowlisted PM project raises ProjectNotAllowlistedError."""
    action = {"type": "create", "summary": "Touch PM project"}
    with pytest.raises(ProjectNotAllowlistedError) as exc_info:
        mapper.map_create(action, project_key="PM")
    assert "not on the allowlist" in str(exc_info.value)


def test_map_update_success(mapper: JiraFieldMapper):
    """Test update action mapping with summary and assignee."""
    action = {
        "type": "update",
        "issue_key": "TEST-105",
        "summary": "Updated task title",
        "assignee": "Arya",
    }
    plan = mapper.map_update(action)

    assert plan.action_type == "update"
    assert plan.issue_key == "TEST-105"
    assert len(plan.tool_calls) == 1
    call = plan.tool_calls[0]
    assert call.tool_name == "jira_update_issue"
    assert call.arguments["issue_key"] == "TEST-105"
    assert call.arguments["fields"]["summary"] == "Updated task title"
    assert call.arguments["fields"]["assignee"] == "712020:arya-account-id"


def test_map_update_no_changed_fields_raises_error(mapper: JiraFieldMapper):
    """Update with no modified fields raises FieldMappingError."""
    action = {"type": "update", "issue_key": "TEST-105"}
    with pytest.raises(FieldMappingError) as exc_info:
        mapper.map_update(action)
    assert "specifies no changed fields" in str(exc_info.value)


def test_map_update_unallowlisted_project_key_raises_error(mapper: JiraFieldMapper):
    """Updating issue in PM project raises ProjectNotAllowlistedError."""
    action = {"type": "update", "issue_key": "PM-55", "summary": "Update PM ticket"}
    with pytest.raises(ProjectNotAllowlistedError) as exc_info:
        mapper.map_update(action)
    assert "not on the allowlist" in str(exc_info.value)


def test_map_transition_success(mapper: JiraFieldMapper):
    """Test transition action mapping to valid target status."""
    action = {
        "type": "transition",
        "issue_key": "TEST-105",
        "target_status": "In Progress",
    }
    plan = mapper.map_transition(action)

    assert plan.action_type == "transition"
    assert plan.issue_key == "TEST-105"
    assert plan.expected_values["target_status"] == "In Progress"
    assert len(plan.tool_calls) == 1
    assert plan.tool_calls[0].tool_name == "jira_get_transitions"


def test_map_transition_invalid_status_raises_error(mapper: JiraFieldMapper):
    """Transition to an invalid status outside the PRD workflow raises FieldMappingError."""
    action = {
        "type": "transition",
        "issue_key": "TEST-105",
        "target_status": "Waiting For Client",
    }
    with pytest.raises(FieldMappingError) as exc_info:
        mapper.map_transition(action)
    assert "Invalid target_status" in str(exc_info.value)


def test_map_flag_blocker_success(mapper: JiraFieldMapper):
    """Test flag_blocker action mapping produces comment and label tool calls."""
    action = {
        "type": "flag_blocker",
        "issue_key": "TEST-105",
        "blocker": "Waiting on AI response schema definition",
    }
    plan = mapper.map_flag_blocker(action)

    assert plan.action_type == "flag_blocker"
    assert plan.issue_key == "TEST-105"
    assert len(plan.tool_calls) == 2

    # Step 1: jira_add_comment
    call_comment = plan.tool_calls[0]
    assert call_comment.tool_name == "jira_add_comment"
    assert call_comment.arguments["issue_key"] == "TEST-105"
    assert call_comment.arguments["comment"] == "Blocked: Waiting on AI response schema definition"

    # Step 2: jira_update_issue with label 'blocked' inside fields
    call_label = plan.tool_calls[1]
    assert call_label.tool_name == "jira_update_issue"
    assert call_label.arguments["issue_key"] == "TEST-105"
    assert call_label.arguments["fields"] == {"labels": ["blocked"]}


def test_map_flag_blocker_missing_reason_raises_error(mapper: JiraFieldMapper):
    """flag_blocker without explanation raises FieldMappingError."""
    action = {"type": "flag_blocker", "issue_key": "TEST-105", "blocker": ""}
    with pytest.raises(FieldMappingError) as exc_info:
        mapper.map_flag_blocker(action)
    assert "must state what blocks the work" in str(exc_info.value)


def test_future_scope_fields_strictly_rejected(mapper: JiraFieldMapper):
    """Future scope fields (due_date, priority, dependencies) must be rejected in PM-92."""
    with pytest.raises(FieldMappingError) as exc1:
        mapper.map_action({"type": "create", "summary": "Task", "due_date": "2026-12-01"})
    assert "due_date" in str(exc1.value)

    with pytest.raises(FieldMappingError) as exc2:
        mapper.map_action({"type": "create", "summary": "Task", "priority": "High"})
    assert "priority" in str(exc2.value)

    with pytest.raises(FieldMappingError) as exc3:
        mapper.map_action({"type": "create", "summary": "Task", "dependencies": ["TEST-1"]})
    assert "dependencies" in str(exc3.value)


@pytest.mark.asyncio
async def test_service_apply_all_four_action_types(jira_service: JiraIssueService):
    """
    End-to-end integration test verifying that JiraIssueService can execute and read-back
    all four supported action types using the field mapper.
    """
    # 1. CREATE
    create_act = {
        "evidence": "I'll build the login screen.",
        "type": "create",
        "summary": "Build login screen",
        "description": "Login form component",
        "assignee": "Dakshya Hegde",
    }
    res_create = await jira_service.apply_action(create_act, project_key="TEST")
    assert res_create.outcome == "success"
    assert res_create.verified_readback is True
    created_key = res_create.jira_key
    assert created_key == "TEST-101"

    # 2. UPDATE
    update_act = {
        "evidence": "Let's rename the task to include signup.",
        "type": "update",
        "issue_key": created_key,
        "summary": "Build login and signup screen",
        "assignee": "Arya",
    }
    res_update = await jira_service.apply_action(update_act)
    assert res_update.outcome == "success"
    assert res_update.verified_readback is True

    # 3. TRANSITION
    transition_act = {
        "evidence": "I finished the implementation.",
        "type": "transition",
        "issue_key": created_key,
        "target_status": "Done",
    }
    res_trans = await jira_service.apply_action(transition_act)
    assert res_trans.outcome == "success"
    assert res_trans.verified_readback is True

    # 4. FLAG BLOCKER
    blocker_act = {
        "evidence": "I'm blocked waiting for API review.",
        "type": "flag_blocker",
        "issue_key": created_key,
        "blocker": "Waiting on API contract signoff",
    }
    res_blocker = await jira_service.apply_action(blocker_act)
    assert res_blocker.outcome == "success"
    assert res_blocker.verified_readback is True


@pytest.mark.asyncio
async def test_service_apply_action_with_pydantic_model(jira_service: JiraIssueService):
    """Verify that Pydantic Action models from core/actions.py work seamlessly."""
    pydantic_action = Action(
        evidence="Rudra will design the API endpoints.",
        type="create",
        summary="Design the Copilot API endpoints",
        assignee="Rudra Somaiya",
    )
    res = await jira_service.apply_action(pydantic_action, project_key="TEST")
    assert res.outcome == "success"
    assert res.verified_readback is True
    assert res.jira_key == "TEST-101"


@pytest.mark.asyncio
async def test_flag_blocker_preserves_existing_labels(jira_service: JiraIssueService, mock_transport):
    """Existing labels on a ticket must never be overwritten when adding 'blocked'."""
    mock_transport.issues["TEST-105"] = {
        "key": "TEST-105",
        "summary": "Backend ticket",
        "status": {"name": "In Progress"},
        "issuetype": {"name": "Task"},
        "labels": ["urgent", "backend"],
        "comments": [],
        "assignee": None,
        "description": None,
    }
    res = await jira_service.apply_action({
        "type": "flag_blocker",
        "issue_key": "TEST-105",
        "blocker": "Waiting on OAuth credentials",
    })
    assert res.outcome == "success"
    assert res.verified_readback is True
    assert mock_transport.issues["TEST-105"]["labels"] == ["urgent", "backend", "blocked"]


@pytest.mark.asyncio
async def test_flag_blocker_aborts_if_existing_labels_unreadable(jira_service: JiraIssueService, mock_transport):
    """If jira_get_issue fails before updating labels, never risk wiping existing labels."""
    mock_transport.issues["TEST-105"] = {
        "key": "TEST-105",
        "summary": "Backend ticket",
        "status": {"name": "In Progress"},
        "issuetype": {"name": "Task"},
        "labels": ["urgent"],
        "comments": [],
        "assignee": None,
        "description": None,
    }
    mock_transport.fail_readback = True
    res = await jira_service.apply_action({
        "type": "flag_blocker",
        "issue_key": "TEST-105",
        "blocker": "Waiting on OAuth credentials",
    })
    assert res.outcome == "failed"
    assert "current labels" in res.error
    assert mock_transport.issues["TEST-105"]["labels"] == ["urgent"]
    assert not any(name == "jira_update_issue" for name, _ in mock_transport.call_history)


@pytest.mark.asyncio
async def test_update_issue_falls_back_to_json_string_fields(jira_service: JiraIssueService, mock_transport):
    """Older mcp-atlassian connectors expecting `fields` as JSON string work automatically."""
    mock_transport.fields_as_string = True
    mock_transport.issues["TEST-105"] = {
        "key": "TEST-105",
        "summary": "Old summary",
        "status": {"name": "To Do"},
        "issuetype": {"name": "Task"},
        "labels": [],
        "comments": [],
        "assignee": None,
        "description": None,
    }
    res = await jira_service.apply_action({
        "type": "update",
        "issue_key": "TEST-105",
        "summary": "New summary",
    })
    assert res.outcome == "success"
    assert mock_transport.issues["TEST-105"]["summary"] == "New summary"
    update_calls = [args for name, args in mock_transport.call_history if name == "jira_update_issue"]
    assert isinstance(update_calls[-1]["fields"], str)


@pytest.mark.asyncio
async def test_jira_get_issue_does_not_truncate_over_4000_chars(jira_client, mock_transport):
    """Ensure JiraMcpClient does not clip large jira_get_issue responses at 4000 chars."""
    long_desc = "Detailed spec " * 400  # > 5,600 chars
    mock_transport.issues["TEST-200"] = {
        "key": "TEST-200",
        "summary": "Large ticket",
        "description": long_desc,
        "status": {"name": "To Do"},
        "labels": ["backend"],
    }
    res = await jira_client.call_tool("jira_get_issue", {"issue_key": "TEST-200"})
    assert res.success is True
    assert res.data is not None
    assert len(res.output_text) > 4000
    assert res.data["description"] == long_desc
