"""Unit Tests for Jira Issue Creation Prototype (PM-91).

Verifies:
1. Issue creation of type 'Task' with summary and description.
2. Unassigned issue handling (omits assignee parameter).
3. Assigned issue handling (includes accountId).
4. Application-level project write guard (blocks PM and unauthorized projects).
5. Read-back verification before confirming success.
6. Safe failure handling on MCP errors or read-back mismatches.
"""

import pytest

from backend.jira.client import JiraMcpClient
from backend.jira.config import ConfigurationError, JiraConfig
from backend.jira.service import JiraIssueService


@pytest.mark.asyncio
async def test_create_issue_success(jira_service: JiraIssueService, mock_transport):
    """Test standard issue creation with summary and description."""
    result = await jira_service.create_issue(
        project_key="TEST",
        summary="Implement login API endpoint",
        description="FastAPI endpoint for user authentication",
    )

    assert result.outcome == "success"
    assert result.jira_key == "TEST-101"
    assert result.summary == "Implement login API endpoint"
    assert result.verified_readback is True
    assert result.jira_url == "https://test-instance.atlassian.net/browse/TEST-101"
    assert result.error is None

    # Check that tool calls were made in order: create -> get_issue (readback)
    assert len(mock_transport.call_history) == 2
    tool_create, args_create = mock_transport.call_history[0]
    tool_get, args_get = mock_transport.call_history[1]

    assert tool_create == "jira_create_issue"
    assert args_create["project_key"] == "TEST"
    assert args_create["summary"] == "Implement login API endpoint"
    assert args_create["description"] == "FastAPI endpoint for user authentication"
    assert args_create["issue_type"] == "Task"

    assert tool_get == "jira_get_issue"
    assert args_get["issue_key"] == "TEST-101"


@pytest.mark.asyncio
async def test_create_issue_unassigned_omits_parameter(jira_service: JiraIssueService, mock_transport):
    """Verify that unassigned issues completely OMIT the assignee key to prevent schema errors."""
    result = await jira_service.create_issue(
        project_key="TEST",
        summary="Create unassigned backlog item",
        assignee=None,
    )

    assert result.outcome == "success"
    assert result.verified_readback is True

    _, args_create = mock_transport.call_history[0]
    # The assignee key MUST be completely omitted
    assert "assignee" not in args_create


@pytest.mark.asyncio
async def test_create_issue_with_assignee(jira_service: JiraIssueService, mock_transport):
    """Verify that assigned issues include the provided accountId."""
    account_id = "712020:a1b2c3d4-5678-90ab"
    result = await jira_service.create_issue(
        project_key="TEST",
        summary="Assign task to engineer",
        assignee=account_id,
    )

    assert result.outcome == "success"
    assert result.verified_readback is True

    _, args_create = mock_transport.call_history[0]
    assert args_create["assignee"] == account_id


@pytest.mark.asyncio
async def test_project_guard_blocks_unallowlisted_pm(jira_service: JiraIssueService, mock_transport):
    """Application-level guard must refuse writes to the graded PM project before calling MCP."""
    result = await jira_service.create_issue(
        project_key="PM",
        summary="Accidental write to graded board",
    )

    assert result.outcome == "failed"
    assert result.verified_readback is False
    assert "Project 'PM' is not on the allowlist" in result.error
    # Ensure NO MCP tool call was made
    assert len(mock_transport.call_history) == 0


@pytest.mark.asyncio
async def test_project_guard_blocks_arbitrary_project(jira_service: JiraIssueService, mock_transport):
    """Application guard blocks unknown projects."""
    result = await jira_service.create_issue(
        project_key="UNKNOWN_PROJ",
        summary="Test task",
    )

    assert result.outcome == "failed"
    assert result.verified_readback is False
    assert "UNKNOWN_PROJ" in result.error
    assert len(mock_transport.call_history) == 0


@pytest.mark.asyncio
async def test_empty_summary_rejected(jira_service: JiraIssueService, mock_transport):
    """Empty or whitespace summary is rejected before calling MCP."""
    result = await jira_service.create_issue(
        project_key="TEST",
        summary="   ",
    )

    assert result.outcome == "failed"
    assert result.verified_readback is False
    assert "summary cannot be empty" in result.error
    assert len(mock_transport.call_history) == 0


@pytest.mark.asyncio
async def test_mcp_create_failure_handled_safely(jira_service: JiraIssueService, mock_transport):
    """If MCP returns an error during create, service reports failure safely."""
    mock_transport.fail_create = True

    result = await jira_service.create_issue(
        project_key="TEST",
        summary="Task that fails creation",
    )

    assert result.outcome == "failed"
    assert result.verified_readback is False
    assert "Failed to create issue" in result.error
    # Only create was attempted; readback was not called
    assert len(mock_transport.call_history) == 1


@pytest.mark.asyncio
async def test_readback_verification_failure_mismatch(jira_service: JiraIssueService, mock_transport):
    """If read-back summary does not match, service reports failure (never false success)."""
    mock_transport.mismatch_readback = True

    result = await jira_service.create_issue(
        project_key="TEST",
        summary="Original expected title",
    )

    assert result.outcome == "failed"
    assert result.verified_readback is False
    assert "Read-back verification mismatch" in result.error


@pytest.mark.asyncio
async def test_readback_verification_failure_not_found(jira_service: JiraIssueService, mock_transport):
    """If read-back fails to retrieve the created issue, report failure."""
    mock_transport.fail_readback = True

    result = await jira_service.create_issue(
        project_key="TEST",
        summary="Task where readback fails",
    )

    assert result.outcome == "failed"
    assert result.verified_readback is False
    assert "could not retrieve created issue" in result.error


@pytest.mark.asyncio
async def test_disallowed_mcp_tool_refused(jira_client: JiraMcpClient):
    """Verify that tools not in the PRD 7 tools (e.g. delete) are blocked at client level."""
    result = await jira_client.call_tool("jira_delete_issue", {"issue_key": "TEST-101"})
    assert result.success is False
    assert "approved Jira tools" in result.output_text


def test_credential_validation():
    """Verify that validate_credentials checks for all required variables."""
    cfg = JiraConfig(jira_url="", jira_username="", jira_api_token="")
    with pytest.raises(ConfigurationError) as exc_info:
        cfg.validate_credentials()
    assert "JIRA_URL" in str(exc_info.value)
    assert "JIRA_USERNAME" in str(exc_info.value)
    assert "JIRA_API_TOKEN" in str(exc_info.value)
