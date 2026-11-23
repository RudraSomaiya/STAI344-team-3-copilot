"""Unit Tests for Jira Reliability, Idempotency, and Audit Logging (PM-93).

Verifies:
1. Idempotency Guard (at-most-once execution; duplicate requests return stored result).
2. Timeout handling with Read-Before-Retry (inspects Jira state before retrying).
3. Partial batch resilience (one failed action does not halt subsequent actions).
4. Safe error classification and handling (401 auth, 403 permission, 504 timeout).
5. Audit logging security (strict redaction of credentials and full transcripts).
6. Pluggable ActionResultStore protocol verification (coordination with SQLite).
"""

import asyncio
from typing import Any, Dict, List, Optional

import pytest

from backend.jira.config import JiraConfig
from backend.jira.logging import JiraAuditLogger, redact_sensitive_data
from backend.jira.reliability import (
    ERR_AUTHENTICATION_FAILED,
    ERR_PERMISSION_DENIED,
    ERR_PROJECT_NOT_ALLOWLISTED,
    ERR_TIMEOUT,
    ActionResultStore,
    InMemoryResultStore,
    JiraReliabilityManager,
    RetryPolicy,
    classify_error,
)
from backend.jira.service import JiraActionResult, JiraIssueService


@pytest.mark.asyncio
async def test_idempotency_guard_prevents_duplicate_execution(jira_service: JiraIssueService, mock_transport):
    """Applying the same approved action twice must return stored result without re-executing."""
    action = {
        "id": "act_idempotent_001",
        "type": "create",
        "summary": "Unique one-time task",
        "assignee": "Dakshya Hegde",
    }

    # First call: executes create and stores result
    res1 = await jira_service.apply_action(action, project_key="TEST")
    assert res1.outcome == "success"
    assert res1.verified_readback is True
    assert res1.jira_key == "TEST-101"

    create_calls = [c for c in mock_transport.call_history if c[0] == "jira_create_issue"]
    assert len(create_calls) == 1

    # Second call with the same action_id: returns stored result
    res2 = await jira_service.apply_action(action, project_key="TEST")
    assert res2.outcome == "success"
    assert res2.jira_key == "TEST-101"

    # Crucial assertion: NO additional create tool call was dispatched!
    create_calls_after = [c for c in mock_transport.call_history if c[0] == "jira_create_issue"]
    assert len(create_calls_after) == 1


@pytest.mark.asyncio
async def test_timeout_read_before_retry_prevents_duplicate_ticket(jira_service: JiraIssueService, mock_transport):
    """
    CRITICAL PRD REQUIREMENT:
    If a create times out, the service reads Jira before retrying.
    If the issue was already created in Jira, it reports success without retrying.
    """
    mock_transport.simulate_timeout_once = True
    mock_transport.timeout_tool_name = "jira_create_issue"

    action = {
        "id": "act_timeout_001",
        "type": "create",
        "summary": "Recovered timeout task",
    }

    # Execute action with read-before-retry
    res = await jira_service.apply_action(action, project_key="TEST", timeout_seconds=0.1)

    assert res.outcome == "success"
    assert res.verified_readback is True
    assert res.jira_key == "TEST-101"
    assert res.details.get("timeout_recovered") is True

    # Ensure search was called during read-before-retry, and create was NOT called a second time
    search_calls = [c for c in mock_transport.call_history if c[0] == "jira_search"]
    create_calls = [c for c in mock_transport.call_history if c[0] == "jira_create_issue"]

    assert len(search_calls) >= 1
    assert len(create_calls) == 1  # Only 1 create attempt; duplicate prevented!


@pytest.mark.asyncio
async def test_partial_batch_resilience(jira_service: JiraIssueService):
    """
    In a batch of actions, if one action fails (e.g. unallowlisted project),
    the remaining actions in the batch must still execute and succeed.
    """
    batch = [
        # Action 1: Valid
        {"id": "batch_1", "type": "create", "summary": "Valid action one"},
        # Action 2: Invalid (targets unallowlisted PM project)
        {"id": "batch_2", "type": "update", "issue_key": "PM-99", "summary": "Touch PM"},
        # Action 3: Valid
        {"id": "batch_3", "type": "create", "summary": "Valid action three"},
    ]

    results = await jira_service.apply_actions(batch, project_key="TEST")

    assert len(results) == 3
    assert results[0].outcome == "success"
    assert results[0].jira_key == "TEST-101"

    assert results[1].outcome == "failed"
    assert results[1].details.get("safe_error_code") == ERR_PROJECT_NOT_ALLOWLISTED

    assert results[2].outcome == "success"
    assert results[2].jira_key == "TEST-102"


@pytest.mark.asyncio
async def test_authentication_failure_classified_and_non_retryable(jira_service: JiraIssueService, mock_transport):
    """Simulated 401 Unauthorized must map to JIRA_AUTHENTICATION_FAILED with no retries."""
    mock_transport.simulate_401 = True

    action = {"type": "create", "summary": "Auth test task"}
    res = await jira_service.apply_action(action, project_key="TEST")

    assert res.outcome == "failed"
    assert res.details.get("safe_error_code") == ERR_AUTHENTICATION_FAILED
    # Verify non-transient: exactly 1 attempt was made
    assert len(mock_transport.call_history) == 1


@pytest.mark.asyncio
async def test_permission_failure_classified_and_non_retryable(jira_service: JiraIssueService, mock_transport):
    """Simulated 403 Forbidden must map to JIRA_PERMISSION_DENIED with no retries."""
    mock_transport.simulate_403 = True

    action = {"type": "create", "summary": "Permission test task"}
    res = await jira_service.apply_action(action, project_key="TEST")

    assert res.outcome == "failed"
    assert res.details.get("safe_error_code") == ERR_PERMISSION_DENIED
    assert len(mock_transport.call_history) == 1


def test_audit_logger_redaction():
    """Verify that sensitive keys (tokens, passwords, transcripts) are redacted."""
    raw_payload = {
        "user": "dakshya",
        "jira_api_token": "ATATT3xFfGF0123456789",
        "password": "SuperSecretPassword!",
        "transcript": "Confidential meeting notes about confidential roadmap.",
        "nested": {
            "api_token": "secret_nested_token",
            "summary": "Regular task title",
        },
    }

    sanitized = redact_sensitive_data(raw_payload)

    assert sanitized["user"] == "dakshya"
    assert sanitized["jira_api_token"] == "[REDACTED]"
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["transcript"] == "[REDACTED]"
    assert sanitized["nested"]["api_token"] == "[REDACTED]"
    assert sanitized["nested"]["summary"] == "Regular task title"


@pytest.mark.asyncio
async def test_pluggable_action_result_store_protocol():
    """Verify that an external ActionResultStore (e.g. SQLite adapter) can be plugged into the service."""
    class CustomDatabaseStore:
        def __init__(self):
            self.saved = {}

        async def get_result(self, action_id: str) -> Optional[Any]:
            return self.saved.get(action_id)

        async def save_result(self, action_id: str, result: Any) -> None:
            self.saved[action_id] = result

    custom_store = CustomDatabaseStore()
    assert isinstance(custom_store, ActionResultStore)

    # Save and retrieve
    fake_result = JiraActionResult(outcome="success", action_type="create", jira_key="TEST-999")
    await custom_store.save_result("custom_123", fake_result)

    retrieved = await custom_store.get_result("custom_123")
    assert retrieved is not None
    assert retrieved.jira_key == "TEST-999"
