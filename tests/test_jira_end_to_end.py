"""End-to-End Integration Scenario Suite for Jira Integration (PM-94).

Explicitly covers all 10 mandatory success and failure scenarios from the PRD and Jira ticket:
1. Successful issue creation.
2. Correct field mapping across all 4 action types (create, update, transition, flag_blocker).
3. Authentication failures (401).
4. Permission failures (403).
5. Invalid or missing fields.
6. Jira / MCP API errors.
7. Timeouts.
8. Retry behaviour with read-before-retry.
9. Duplicate-request protection (Idempotency).
10. Read-back verification (success vs mismatch).
"""

import asyncio
import json
from typing import Any, Dict

import pytest

from backend.jira.config import JiraConfig
from backend.jira.reliability import (
    ERR_ACTION_NOT_APPROVED,
    ERR_AUTHENTICATION_FAILED,
    ERR_INVALID_PAYLOAD,
    ERR_PERMISSION_DENIED,
    ERR_PROJECT_NOT_ALLOWLISTED,
    ERR_READBACK_FAILED,
    ERR_TIMEOUT,
)
from backend.jira.service import JiraIssueService
from core.actions import Action


# ---------------------------------------------------------------------------
# Scenario 1: Successful Issue Creation
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scenario_1_successful_issue_creation(jira_service: JiraIssueService, mock_transport):
    """Scenario 1: Creates a new issue of type Task in project TEST with read-back verification."""
    result = await jira_service.create_issue(
        project_key="TEST",
        summary="Build backend Jira integration prototype",
        description="Implements issue creation via community mcp-atlassian server.",
        assignee="Dakshya Hegde",
    )

    assert result.outcome == "success"
    assert result.jira_key == "TEST-101"
    assert result.verified_readback is True
    assert result.jira_url == "https://test-instance.atlassian.net/browse/TEST-101"

    # Verify MCP tool sequence: create -> get_issue (read-back)
    assert len(mock_transport.call_history) == 2
    assert mock_transport.call_history[0][0] == "jira_create_issue"
    assert mock_transport.call_history[1][0] == "jira_get_issue"


# ---------------------------------------------------------------------------
# Scenario 2: Correct Field Mapping Across All 4 Action Types
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scenario_2_correct_field_mapping_all_four_types(jira_service: JiraIssueService, mock_transport):
    """Scenario 2: Validates transformations for create, update, transition, flag_blocker."""
    # 2.1 CREATE
    act_create = Action(
        evidence="Dakshya will implement the field mapper.",
        type="create",
        summary="Implement Jira field mapper",
        description="Maps domain actions to MCP tool arguments",
        assignee="Dakshya Hegde",
    )
    res_create = await jira_service.apply_action(act_create, project_key="TEST")
    assert res_create.outcome == "success"
    assert res_create.verified_readback is True
    created_key = res_create.jira_key

    # 2.2 UPDATE
    act_update = Action(
        evidence="Arya takes over the field mapper maintenance.",
        type="update",
        issue_key=created_key,
        summary="Maintain Jira field mapper",
        assignee="Arya",
    )
    res_update = await jira_service.apply_action(act_update)
    assert res_update.outcome == "success"
    assert res_update.verified_readback is True

    # 2.3 TRANSITION
    act_trans = Action(
        evidence="The field mapper code is done.",
        type="transition",
        issue_key=created_key,
        target_status="Done",
    )
    res_trans = await jira_service.apply_action(act_trans)
    assert res_trans.outcome == "success"
    assert res_trans.verified_readback is True

    # 2.4 FLAG BLOCKER
    act_blocker = Action(
        evidence="I'm blocked on the AI response schema.",
        type="flag_blocker",
        issue_key=created_key,
        blocker="Waiting for AI response schema from Rudra",
    )
    res_blocker = await jira_service.apply_action(act_blocker)
    assert res_blocker.outcome == "success"
    assert res_blocker.verified_readback is True


# ---------------------------------------------------------------------------
# Scenario 3: Authentication Failures
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scenario_3_authentication_failure(jira_service: JiraIssueService, mock_transport):
    """Scenario 3: 401 Unauthorized maps to JIRA_AUTHENTICATION_FAILED with no retries."""
    mock_transport.simulate_401 = True

    action = {"type": "create", "summary": "Auth failure test"}
    res = await jira_service.apply_action(action, project_key="TEST")

    assert res.outcome == "failed"
    assert res.verified_readback is False
    assert res.details.get("safe_error_code") == ERR_AUTHENTICATION_FAILED
    # Exactly one attempt (non-transient error)
    assert len(mock_transport.call_history) == 1


# ---------------------------------------------------------------------------
# Scenario 4: Permission Failures
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scenario_4_permission_failure(jira_service: JiraIssueService, mock_transport):
    """Scenario 4: 403 Forbidden maps to JIRA_PERMISSION_DENIED with no retries."""
    mock_transport.simulate_403 = True

    action = {"type": "create", "summary": "Permission failure test"}
    res = await jira_service.apply_action(action, project_key="TEST")

    assert res.outcome == "failed"
    assert res.verified_readback is False
    assert res.details.get("safe_error_code") == ERR_PERMISSION_DENIED
    assert len(mock_transport.call_history) == 1


# ---------------------------------------------------------------------------
# Scenario 5: Invalid or Missing Fields
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scenario_5_invalid_or_missing_fields(jira_service: JiraIssueService):
    """Scenario 5: Rejects invalid payloads upfront before calling MCP."""
    # 5.1 Empty summary on create
    res1 = await jira_service.apply_action({"type": "create", "summary": ""}, project_key="TEST")
    assert res1.outcome == "failed"
    assert "summary cannot be empty" in res1.error.lower()

    # 5.2 Missing blocker reason on flag_blocker
    res2 = await jira_service.apply_action({"type": "flag_blocker", "issue_key": "TEST-100", "blocker": ""})
    assert res2.outcome == "failed"
    assert "must state what blocks the work" in res2.error.lower()

    # 5.3 Invalid target_status on transition
    res3 = await jira_service.apply_action({"type": "transition", "issue_key": "TEST-100", "target_status": "InvalidStatus"})
    assert res3.outcome == "failed"
    assert "invalid target_status" in res3.error.lower()

    # 5.4 Project not allowlisted (e.g. attempting to touch graded PM board)
    res4 = await jira_service.apply_action({"type": "create", "summary": "Touch PM"}, project_key="PM")
    assert res4.outcome == "failed"
    assert res4.details.get("safe_error_code") == ERR_PROJECT_NOT_ALLOWLISTED


# ---------------------------------------------------------------------------
# Scenario 6: Jira Errors
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scenario_6_jira_api_errors(jira_service: JiraIssueService, mock_transport):
    """Scenario 6: Generic API errors from Jira MCP are caught and reported safely."""
    mock_transport.fail_create = True

    action = {"type": "create", "summary": "Task failing in Jira API"}
    res = await jira_service.apply_action(action, project_key="TEST")

    assert res.outcome == "failed"
    assert res.verified_readback is False
    assert "Failed to create issue" in res.error


# ---------------------------------------------------------------------------
# Scenario 7: Timeouts
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scenario_7_timeouts_exhausted(jira_service: JiraIssueService, mock_transport):
    """Scenario 7: When an operation continuously times out, it reports a safe JIRA_TIMEOUT error."""
    mock_transport.simulate_timeout = True

    action = {"type": "create", "summary": "Task timing out completely"}
    res = await jira_service.apply_action(action, project_key="TEST", timeout_seconds=0.05)

    assert res.outcome == "failed"
    assert res.verified_readback is False
    assert res.details.get("safe_error_code") == ERR_TIMEOUT


# ---------------------------------------------------------------------------
# Scenario 8: Retry Behaviour with Read-Before-Retry
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scenario_8_retry_with_read_before_retry(jira_service: JiraIssueService, mock_transport):
    """
    Scenario 8: If a write times out, inspects Jira before retrying.
    Detects that Jira processed the write, preventing duplicate tickets.
    """
    mock_transport.simulate_timeout_once = True
    mock_transport.timeout_tool_name = "jira_create_issue"

    action = {"type": "create", "summary": "Task with timeout recovery"}
    res = await jira_service.apply_action(action, project_key="TEST", timeout_seconds=0.05)

    assert res.outcome == "success"
    assert res.verified_readback is True
    assert res.details.get("timeout_recovered") is True


@pytest.mark.asyncio
async def test_update_readback_accepts_mcp_atlassian_snake_case_assignee(jira_service: JiraIssueService, mock_transport):
    """Live mcp-atlassian jira_get_issue returns snake_case assignee keys (account_id, display_name)."""
    mock_transport.issues["TEST-203"] = {
        "key": "TEST-203",
        "summary": "Verify snake_case assignee",
        "description": None,
        "assignee": None,
        "status": {"name": "To Do"},
        "issuetype": {"name": "Task"},
        "labels": [],
    }
    orig_call_tool = mock_transport.call_tool

    async def snake_case_readback(name: str, arguments: Dict[str, Any]):
        res = await orig_call_tool(name, arguments)
        if name == "jira_get_issue" and not getattr(res, "is_error", False):
            payload = json.loads(res.content[0].text)
            payload["assignee"] = {
                "account_id": payload.get("assignee"),
                "display_name": "Arya Yadav",
                "name": "Arya Yadav",
                "email": None,
            }
            res.content[0].text = json.dumps(payload)
        return res

    mock_transport.call_tool = snake_case_readback
    res = await jira_service.apply_action(
        {"type": "update", "issue_key": "TEST-203", "assignee": "Arya"},
        timeout_seconds=1.0,
    )
    assert res.outcome == "success"
    assert res.verified_readback is True

    # Crucial assertion: exactly 1 create was sent; retry was avoided!
    create_calls = [c for c in mock_transport.call_history if c[0] == "jira_create_issue"]
    assert len(create_calls) == 1


# ---------------------------------------------------------------------------
# Scenario 9: Duplicate-Request Protection (Idempotency)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scenario_9_idempotency_duplicate_protection(jira_service: JiraIssueService, mock_transport):
    """Scenario 9: Repeating an already-applied action returns the stored result with 0 additional calls."""
    action = {
        "id": "act_scenario_9_unique",
        "type": "create",
        "summary": "Idempotent task",
    }

    res1 = await jira_service.apply_action(action, project_key="TEST")
    assert res1.outcome == "success"
    assert res1.jira_key == "TEST-101"

    # Re-apply same action
    res2 = await jira_service.apply_action(action, project_key="TEST")
    assert res2.outcome == "success"
    assert res2.jira_key == "TEST-101"

    # Tool calls for create should remain exactly 1
    create_calls = [c for c in mock_transport.call_history if c[0] == "jira_create_issue"]
    assert len(create_calls) == 1


# ---------------------------------------------------------------------------
# Scenario 10: Read-Back Verification (Success vs Mismatch)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scenario_10_readback_verification(jira_service: JiraIssueService, mock_transport):
    """Scenario 10: Ensures success is NEVER reported if read-back detects data corruption or mismatch."""
    mock_transport.mismatch_readback = True

    action = {"type": "create", "summary": "Expected task title"}
    res = await jira_service.apply_action(action, project_key="TEST")

    assert res.outcome == "failed"
    assert res.verified_readback is False
    assert res.details.get("safe_error_code") == ERR_READBACK_FAILED
    assert "Read-back verification mismatch" in res.error


@pytest.mark.asyncio
async def test_create_readback_fails_when_assignee_does_not_stick(jira_service: JiraIssueService, mock_transport):
    """Create read-back fails if Jira returns an unassigned/different assignee than requested."""
    orig_call_tool = mock_transport.call_tool

    async def drop_assignee_on_get(name: str, arguments: Dict[str, Any]):
        res = await orig_call_tool(name, arguments)
        if name == "jira_get_issue" and not getattr(res, "is_error", False):
            payload = json.loads(res.content[0].text)
            payload["assignee"] = None
            res.content[0].text = json.dumps(payload)
        return res

    mock_transport.call_tool = drop_assignee_on_get

    res = await jira_service.create_issue(
        project_key="TEST",
        summary="Implement assignee readback guard",
        assignee="Dakshya Hegde",
    )
    assert res.outcome == "failed"
    assert res.verified_readback is False
    assert "assignee" in res.error.lower()


@pytest.mark.asyncio
async def test_create_readback_accepts_jira_cloud_nested_assignee_object(jira_service: JiraIssueService, mock_transport):
    """Create read-back succeeds when mcp-atlassian nests assignee displayName/accountId under fields."""
    orig_call_tool = mock_transport.call_tool

    async def nested_cloud_get(name: str, arguments: Dict[str, Any]):
        res = await orig_call_tool(name, arguments)
        if name == "jira_get_issue" and not getattr(res, "is_error", False):
            payload = json.loads(res.content[0].text)
            res.content[0].text = json.dumps(
                {
                    "key": payload["key"],
                    "fields": {
                        "summary": payload["summary"],
                        "assignee": {"displayName": "Dakshya Hegde"},
                    },
                }
            )
        return res

    mock_transport.call_tool = nested_cloud_get

    res = await jira_service.create_issue(
        project_key="TEST",
        summary="Support Jira Cloud nested assignee object",
        assignee="Dakshya Hegde",
    )
    assert res.outcome == "success"
    assert res.verified_readback is True


@pytest.mark.asyncio
async def test_update_readback_fails_when_changed_description_or_assignee_mismatches(
    jira_service: JiraIssueService, mock_transport
):
    """Update read-back checks changed description and assignee, not only summary."""
    mock_transport.issues["TEST-201"] = {
        "key": "TEST-201",
        "summary": "Stable summary",
        "description": "Old description",
        "assignee": "712020:dakshya-account-id",
        "status": {"name": "To Do"},
        "issuetype": {"name": "Task"},
        "labels": [],
    }
    orig_call_tool = mock_transport.call_tool

    async def stale_assignee_get(name: str, arguments: Dict[str, Any]):
        res = await orig_call_tool(name, arguments)
        if name == "jira_get_issue" and not getattr(res, "is_error", False):
            payload = json.loads(res.content[0].text)
            payload["assignee"] = {"accountId": "712020:dakshya-account-id"}
            res.content[0].text = json.dumps(payload)
        return res

    mock_transport.call_tool = stale_assignee_get
    res = await jira_service.apply_action(
        {"type": "update", "issue_key": "TEST-201", "assignee": "Arya", "description": "Updated body"}
    )
    assert res.outcome == "failed"
    assert res.verified_readback is False
    assert res.details.get("safe_error_code") == ERR_READBACK_FAILED


@pytest.mark.asyncio
async def test_update_assignee_only_recovers_after_timeout(jira_service: JiraIssueService, mock_transport):
    """Read-before-retry recovers when an update only changes assignee (without changing summary)."""
    mock_transport.issues["TEST-202"] = {
        "key": "TEST-202",
        "summary": "Unchanged title",
        "description": None,
        "assignee": "712020:dakshya-account-id",
        "status": {"name": "In Progress"},
        "issuetype": {"name": "Task"},
        "labels": [],
    }
    orig_call_tool = mock_transport.call_tool

    async def timeout_after_write(name: str, arguments: Dict[str, Any]):
        if name == "jira_update_issue" and not getattr(timeout_after_write, "timed_out", False):
            timeout_after_write.timed_out = True
            mock_transport.issues["TEST-202"]["assignee"] = "712020:arya-account-id"
            raise asyncio.TimeoutError("Transient update timeout after write succeeded")
        res = await orig_call_tool(name, arguments)
        if name == "jira_get_issue" and not getattr(res, "is_error", False):
            payload = json.loads(res.content[0].text)
            payload["fields"] = {
                "summary": payload["summary"],
                "assignee": {"accountId": payload["assignee"]},
            }
            res.content[0].text = json.dumps(payload)
        return res

    mock_transport.call_tool = timeout_after_write
    res = await jira_service.apply_action(
        {"type": "update", "issue_key": "TEST-202", "assignee": "Arya"},
        timeout_seconds=0.1,
    )
    assert res.outcome == "success"
    assert res.verified_readback is True
    assert res.details.get("timeout_recovered") is True


@pytest.mark.asyncio
async def test_update_readback_accepts_mcp_atlassian_snake_case_assignee(jira_service: JiraIssueService, mock_transport):
    """Live mcp-atlassian jira_get_issue returns snake_case assignee keys (account_id, display_name)."""
    mock_transport.issues["TEST-203"] = {
        "key": "TEST-203",
        "summary": "Verify snake_case assignee",
        "description": None,
        "assignee": None,
        "status": {"name": "To Do"},
        "issuetype": {"name": "Task"},
        "labels": [],
    }
    orig_call_tool = mock_transport.call_tool

    async def snake_case_readback(name: str, arguments: Dict[str, Any]):
        res = await orig_call_tool(name, arguments)
        if name == "jira_get_issue" and not getattr(res, "is_error", False):
            payload = json.loads(res.content[0].text)
            payload["assignee"] = {
                "account_id": payload.get("assignee"),
                "display_name": "Arya Yadav",
                "name": "Arya Yadav",
                "email": None,
            }
            res.content[0].text = json.dumps(payload)
        return res

    mock_transport.call_tool = snake_case_readback
    res = await jira_service.apply_action(
        {"type": "update", "issue_key": "TEST-203", "assignee": "Arya"},
        timeout_seconds=1.0,
    )
    assert res.outcome == "success"
    assert res.verified_readback is True
