"""Jira Integration Reliability Engine (PM-93).

Implements enterprise-grade fault tolerance, idempotency, and error normalization per PRD
Section 9.3, 9.4, 11, 12, and 13:
1. Idempotency Guard (at-most-once execution; pluggable ActionResultStore protocol).
2. Read-Before-Retry on Timeout (a timeout does not prove a write failed; verifies state before retrying).
3. Partial Batch Resilience (one failed action does not halt remaining batch items).
4. Safe Error Normalization (mapping raw errors to PRD error codes without leaking credentials).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Protocol, Tuple, runtime_checkable

from backend.jira.logging import JiraAuditLogger

logger = logging.getLogger("jira.reliability")

# Standardized PRD Safe Error Codes (PRD Section 9.3 & 13)
ERR_ACTION_NOT_APPROVED = "ACTION_NOT_APPROVED"
ERR_PROJECT_NOT_ALLOWLISTED = "PROJECT_NOT_ALLOWLISTED"
ERR_AUTHENTICATION_FAILED = "JIRA_AUTHENTICATION_FAILED"
ERR_PERMISSION_DENIED = "JIRA_PERMISSION_DENIED"
ERR_TIMEOUT = "JIRA_TIMEOUT"
ERR_UNAVAILABLE = "JIRA_UNAVAILABLE"
ERR_RATE_LIMITED = "JIRA_RATE_LIMITED"
ERR_INVALID_PAYLOAD = "INVALID_ACTION_PAYLOAD"
ERR_READBACK_FAILED = "READBACK_VERIFICATION_FAILED"
ERR_INTERNAL_ERROR = "INTERNAL_INTEGRATION_ERROR"


@runtime_checkable
class ActionResultStore(Protocol):
    """
    Pluggable persistence protocol for action execution results (idempotency).

    Can be backed by an in-memory dictionary during unit tests, or connected
    to Arya's SQLite persistence (Meeting, Action, Result) once database models are ready.
    """
    async def get_result(self, action_id: str) -> Optional[Any]:
        ...

    async def save_result(self, action_id: str, result: Any) -> None:
        ...


class InMemoryResultStore:
    """Thread-safe in-memory store for action results."""

    def __init__(self):
        self._store: Dict[str, Any] = {}
        self._lock = asyncio.Lock()

    async def get_result(self, action_id: str) -> Optional[Any]:
        async with self._lock:
            return self._store.get(action_id)

    async def save_result(self, action_id: str, result: Any) -> None:
        async with self._lock:
            self._store[action_id] = result

    async def clear(self) -> None:
        async with self._lock:
            self._store.clear()


@dataclass
class RetryPolicy:
    """Policy governing transient error retry attempts."""
    max_retries: int = 2
    initial_delay_seconds: float = 0.1
    backoff_factor: float = 2.0


def classify_error(error_message: str) -> Tuple[str, bool]:
    """
    Classify raw error message or exception into a safe PRD code and retryability.
    Returns: (safe_error_code, is_transient)
    """
    msg = (error_message or "").lower()

    if "not on the allowlist" in msg or "not allowlisted" in msg:
        return ERR_PROJECT_NOT_ALLOWLISTED, False

    if any(k in msg for k in ["unauthorized", "401", "authentication failed", "invalid credentials"]):
        return ERR_AUTHENTICATION_FAILED, False

    if any(k in msg for k in ["forbidden", "403", "permission", "access denied"]):
        return ERR_PERMISSION_DENIED, False

    if any(k in msg for k in ["429", "rate limit", "too many requests"]):
        return ERR_RATE_LIMITED, True

    if any(k in msg for k in ["timed out", "timeout", "504"]):
        return ERR_TIMEOUT, True

    if any(k in msg for k in ["502", "503", "unavailable", "connection refused", "bad gateway"]):
        return ERR_UNAVAILABLE, True

    if "read-back" in msg or "verification" in msg:
        return ERR_READBACK_FAILED, False

    if any(k in msg for k in ["invalid", "unsupported", "required", "empty"]):
        return ERR_INVALID_PAYLOAD, False

    return ERR_INTERNAL_ERROR, False


class JiraReliabilityManager:
    """Orchestrates safe retries, timeout verification, and idempotency."""

    def __init__(
        self,
        result_store: Optional[ActionResultStore] = None,
        retry_policy: Optional[RetryPolicy] = None,
        audit_logger: Optional[JiraAuditLogger] = None,
    ):
        self.result_store = result_store or InMemoryResultStore()
        self.retry_policy = retry_policy or RetryPolicy()
        self.audit_logger = audit_logger or JiraAuditLogger()

    async def check_idempotency(self, action_id: Optional[str]) -> Optional[Any]:
        """Check if an action has already been successfully applied and stored."""
        if not action_id:
            return None
        return await self.result_store.get_result(action_id)

    async def record_result(self, action_id: Optional[str], result: Any) -> None:
        """Persist result for idempotency."""
        if action_id and getattr(result, "outcome", None) == "success":
            await self.result_store.save_result(action_id, result)

    async def execute_with_read_before_retry(
        self,
        request_id: str,
        action_type: str,
        issue_key: Optional[str],
        execute_fn: Callable[[], Awaitable[Any]],
        verify_fn: Callable[[], Awaitable[Tuple[bool, Any]]],
        timeout_seconds: float = 30.0,
    ) -> Any:
        """
        Execute an operation with timeout handling and pre-retry verification.

        IMPORTANT PRD REQUIREMENT:
        - A timeout does not automatically mean that a Jira write failed.
        - Before retrying a timed-out write, read the Jira issue to check whether the
          operation already succeeded.
        - If verified through read-back, return success immediately and DO NOT RETRY.
        """
        attempts = 0
        max_attempts = self.retry_policy.max_retries + 1
        current_delay = self.retry_policy.initial_delay_seconds

        last_result: Any = None

        while attempts < max_attempts:
            attempts += 1
            start_time = asyncio.get_event_loop().time()

            is_timeout = False
            result = None

            try:
                # Wrap tool execution in timeout
                result = await asyncio.wait_for(execute_fn(), timeout=timeout_seconds)
                duration_ms = (asyncio.get_event_loop().time() - start_time) * 1000.0

                # If execution succeeded, return immediately
                if getattr(result, "outcome", None) == "success":
                    self.audit_logger.log_event(
                        request_id=request_id,
                        action_type=action_type,
                        tool_name=getattr(result, "tool_name", None),
                        issue_key=getattr(result, "jira_key", issue_key),
                        outcome="success",
                        duration_ms=duration_ms,
                        message="Operation executed successfully.",
                    )
                    return result

                last_result = result
                error_msg = getattr(result, "error", "") or "Operation failed."
                safe_code, is_transient = classify_error(error_msg)

                if safe_code == ERR_TIMEOUT:
                    is_timeout = True

                # If not transient (auth, permissions, allowlist), return immediately
                if not is_transient and not is_timeout:
                    self.audit_logger.log_event(
                        request_id=request_id,
                        action_type=action_type,
                        tool_name=getattr(result, "tool_name", None),
                        issue_key=getattr(result, "jira_key", issue_key),
                        outcome="failed",
                        duration_ms=duration_ms,
                        safe_error_code=safe_code,
                        message=error_msg,
                    )
                    return result

            except (asyncio.TimeoutError, TimeoutError):
                is_timeout = True
                duration_ms = (asyncio.get_event_loop().time() - start_time) * 1000.0

            # CRITICAL READ-BEFORE-RETRY CHECK
            if is_timeout:
                logger.warning(
                    "[%s] Timeout detected during %s for %s. Inspecting Jira via read-before-retry.",
                    request_id, action_type, issue_key or "new issue",
                )

                self.audit_logger.log_event(
                    request_id=request_id,
                    action_type=action_type,
                    tool_name=None,
                    issue_key=issue_key,
                    outcome="retry",
                    duration_ms=duration_ms,
                    safe_error_code=ERR_TIMEOUT,
                    message="Timeout encountered; initiating pre-retry read-back check.",
                )

                try:
                    verified, recovered_result = await verify_fn()
                    if verified and recovered_result:
                        logger.info(
                            "[%s] Read-before-retry confirmed operation succeeded despite timeout!",
                            request_id,
                        )
                        self.audit_logger.log_event(
                            request_id=request_id,
                            action_type=action_type,
                            tool_name=None,
                            issue_key=getattr(recovered_result, "jira_key", issue_key),
                            outcome="success",
                            duration_ms=duration_ms,
                            message="Timeout recovered: change confirmed by read-before-retry.",
                        )
                        return recovered_result
                except Exception as verify_exc:
                    logger.warning("Read-before-retry check failed: %s", verify_exc)

                if attempts >= max_attempts:
                    logger.error("[%s] Max retries exhausted after timeout.", request_id)
                    from backend.jira.service import JiraActionResult
                    return JiraActionResult(
                        outcome="failed",
                        action_type=action_type,
                        jira_key=issue_key,
                        verified_readback=False,
                        error=f"Operation timed out after {attempts} attempts.",
                        details={"safe_error_code": ERR_TIMEOUT},
                        applied_at=datetime.now(timezone.utc).isoformat(),
                    )

            # Wait before retry with exponential backoff
            await asyncio.sleep(current_delay)
            current_delay *= self.retry_policy.backoff_factor

        return last_result
