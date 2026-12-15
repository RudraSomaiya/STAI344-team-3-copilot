"""Jira Issue Service.

Implements Jira issue operations through the community mcp-atlassian server:
- Prototype Jira issue creation (PM-91)
- Jira field mapping and multi-action execution (PM-92): create, update, transition, flag_blocker
- Reliability, Idempotency, and Audit Logging (PM-93):
  1. Idempotency Guard (at-most-once execution; pluggable ActionResultStore).
  2. Read-Before-Retry on Timeout (inspects Jira before retrying).
  3. Partial Batch Resilience (one failed action does not halt the batch).
  4. Safe Error Codes and Structured Redacted Audit Logging.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from backend.jira.client import JiraMcpClient, find_first_key
from backend.jira.config import JiraConfig, ProjectNotAllowlistedError
from backend.jira.logging import AuditTimer, JiraAuditLogger
from backend.jira.mapper import ActionMappingPlan, FieldMappingError, JiraFieldMapper
from backend.jira.reliability import (
    ERR_ACTION_NOT_APPROVED,
    ERR_AUTHENTICATION_FAILED,
    ERR_INTERNAL_ERROR,
    ERR_PERMISSION_DENIED,
    ERR_PROJECT_NOT_ALLOWLISTED,
    ERR_READBACK_FAILED,
    ERR_TIMEOUT,
    ActionResultStore,
    InMemoryResultStore,
    JiraReliabilityManager,
    RetryPolicy,
    classify_error,
)

logger = logging.getLogger(__name__)


@dataclass
class JiraActionResult:
    """Standardized result for any Jira action execution."""
    outcome: str  # "success" | "failed"
    action_type: str
    jira_key: Optional[str] = None
    jira_url: Optional[str] = None
    verified_readback: bool = False
    error: Optional[str] = None
    action_id: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    applied_at: str = ""


# Alias for PM-91 backwards compatibility
@dataclass
class JiraCreateResult:
    """Standardized result for Jira issue creation."""
    outcome: str  # "success" | "failed"
    jira_key: Optional[str] = None
    jira_url: Optional[str] = None
    summary: str = ""
    verified_readback: bool = False
    error: Optional[str] = None
    created_at: str = ""


class JiraIssueService:
    """Service handling Jira issue lifecycle operations via MCP with full reliability."""

    def __init__(
        self,
        config: JiraConfig,
        client: JiraMcpClient,
        result_store: Optional[ActionResultStore] = None,
        retry_policy: Optional[RetryPolicy] = None,
        audit_logger: Optional[JiraAuditLogger] = None,
    ):
        self.config = config
        self.client = client
        self.mapper = JiraFieldMapper(config=self.config)
        self.audit_logger = audit_logger or JiraAuditLogger()
        self.reliability = JiraReliabilityManager(
            result_store=result_store or InMemoryResultStore(),
            retry_policy=retry_policy or RetryPolicy(),
            audit_logger=self.audit_logger,
        )

    def _extract_issue_key(self, project_key: str, data: Optional[Dict[str, Any]], text: str) -> Optional[str]:
        """Extract created issue key from tool JSON or text output."""
        if data:
            key = find_first_key(data, "key")
            if key and str(key).upper().startswith(f"{project_key}-"):
                return str(key).upper()

        match = re.search(rf"\b({re.escape(project_key)}-\d+)\b", text, re.IGNORECASE)
        if match:
            return match.group(1).upper()

        return None

    def _extract_transitions(self, data: Optional[Dict[str, Any]], text: str) -> List[Dict[str, Any]]:
        """Extract list of available transition objects from tool result."""
        if isinstance(data, dict):
            transitions = data.get("transitions")
            if isinstance(transitions, list):
                return transitions
        elif isinstance(data, list):
            return data
        return []

    def _find_matching_transition_id(self, transitions: List[Dict[str, Any]], target_status: str) -> Optional[str]:
        """Match transition by name or target status name (case-insensitive)."""
        target_norm = target_status.strip().lower()
        for t in transitions:
            t_name = str(t.get("name", "")).strip().lower()
            to_obj = t.get("to")
            to_name = str(to_obj.get("name", "")).strip().lower() if isinstance(to_obj, dict) else ""

            if t_name == target_norm or to_name == target_norm:
                return str(t.get("id"))
        return None

    async def create_issue(
        self,
        project_key: str,
        summary: str,
        description: Optional[str] = None,
        assignee: Optional[str] = None,
    ) -> JiraCreateResult:
        """
        Create a new Jira issue of type 'Task' with application guard and read-back verification (PM-91).
        """
        action_dict = {
            "type": "create",
            "summary": summary,
            "description": description,
            "assignee": assignee,
        }
        res = await self.apply_action(action_dict, project_key=project_key)
        return JiraCreateResult(
            outcome=res.outcome,
            jira_key=res.jira_key,
            jira_url=res.jira_url,
            summary=summary or "",
            verified_readback=res.verified_readback,
            error=res.error,
            created_at=res.applied_at,
        )

    async def get_open_tickets(
        self,
        project_key: Optional[str] = None,
        max_results: int = 50,
        raise_on_error: bool = False,
    ) -> List[Dict[str, Any]]:
        """Fetch open/active tickets for a project in canonical PRD §7.2 format (PM-123).

        Args:
            project_key: Jira project key (defaults to config.projects_filter or 'TEST').
            max_results: Max tickets to retrieve.
            raise_on_error: Whether to raise SnapshotError on failure.

        Returns:
            List of dicts: [{'key': ..., 'status': ..., 'summary': ..., 'assignee': ...}]
        """
        from backend.jira.snapshot import get_open_tickets as fetch_snapshot

        target_project = project_key or self.config.projects_filter or "TEST"
        return await fetch_snapshot(
            project_key=target_project,
            client=self.client,
            config=self.config,
            audit_logger=self.audit_logger,
            max_results=max_results,
            raise_on_error=raise_on_error,
        )

    async def apply_actions(
        self,
        actions: List[Any],
        project_key: str = "TEST",
        request_id: Optional[str] = None,
    ) -> List[JiraActionResult]:
        """
        Execute a batch of approved actions with partial failure resilience (PM-93).
        One failed action does NOT prevent other approved actions from being processed.
        """
        req_id = request_id or f"req_{uuid.uuid4().hex[:8]}"
        results: List[JiraActionResult] = []

        for action in actions:
            try:
                res = await self.apply_action(action, project_key=project_key, request_id=req_id)
                results.append(res)
            except Exception as exc:
                logger.error("[%s] Unexpected exception applying action: %s", req_id, exc)
                act_type = getattr(action, "type", "unknown") if hasattr(action, "type") else action.get("type", "unknown")
                act_id = getattr(action, "id", None) if hasattr(action, "id") else action.get("id")
                safe_code, _ = classify_error(str(exc))
                results.append(
                    JiraActionResult(
                        outcome="failed",
                        action_type=act_type,
                        action_id=act_id,
                        verified_readback=False,
                        error=f"Internal failure: {exc}",
                        details={"safe_error_code": safe_code},
                        applied_at=datetime.now(timezone.utc).isoformat(),
                    )
                )

        return results

    async def apply_action(
        self,
        action: Any,
        project_key: str = "TEST",
        request_id: Optional[str] = None,
        timeout_seconds: float = 30.0,
    ) -> JiraActionResult:
        """
        Execute an approved Action proposal against Jira via MCP with full reliability safeguards:
        - Idempotency: already-applied actions return stored results without executing again.
        - Read-Before-Retry on Timeout: verifies state before retrying.
        - Read-Back Verification: 100% of reported successes are verified.
        - Structured Redacted Audit Logging.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        req_id = request_id or f"req_{uuid.uuid4().hex[:8]}"

        action_id = getattr(action, "id", None) if hasattr(action, "id") else (
            action.get("id") if isinstance(action, dict) else None
        )

        # 1. Idempotency Check (PRD Section 9.4 & 13)
        stored_result = await self.reliability.check_idempotency(action_id)
        if stored_result:
            logger.info("[%s] Idempotency: Action %s already applied. Returning stored result.", req_id, action_id)
            self.audit_logger.log_event(
                request_id=req_id,
                action_type=getattr(stored_result, "action_type", "unknown"),
                tool_name=None,
                issue_key=getattr(stored_result, "jira_key", None),
                outcome="success",
                duration_ms=0.0,
                message="Idempotent replay: returned stored result.",
            )
            return stored_result

        # 2. Map action and validate
        try:
            plan: ActionMappingPlan = self.mapper.map_action(action, project_key=project_key)
        except (FieldMappingError, ProjectNotAllowlistedError) as exc:
            logger.warning("[%s] Field mapping or allowlist rejection: %s", req_id, exc)
            safe_code, _ = classify_error(str(exc))
            fail_res = JiraActionResult(
                outcome="failed",
                action_type=getattr(action, "type", "unknown") if hasattr(action, "type") else action.get("type", "unknown"),
                action_id=action_id,
                jira_key=getattr(action, "issue_key", None) if hasattr(action, "issue_key") else action.get("issue_key"),
                verified_readback=False,
                error=str(exc),
                details={"safe_error_code": safe_code},
                applied_at=now_iso,
            )
            self.audit_logger.log_event(
                request_id=req_id,
                action_type=fail_res.action_type,
                outcome="failed",
                duration_ms=0.0,
                safe_error_code=safe_code,
                message=str(exc),
            )
            return fail_res

        # 3. Define execution & read-before-retry verification functions
        execute_fn = lambda: self._execute_plan_dispatch(plan, project_key, now_iso, action_id)
        verify_fn = lambda: self._verify_action_state(plan, project_key, now_iso, action_id)

        # 4. Execute with read-before-retry reliability
        result = await self.reliability.execute_with_read_before_retry(
            request_id=req_id,
            action_type=plan.action_type,
            issue_key=plan.issue_key,
            execute_fn=execute_fn,
            verify_fn=verify_fn,
            timeout_seconds=timeout_seconds,
        )

        # 5. Persist success for idempotency
        if result and result.outcome == "success":
            await self.reliability.record_result(action_id, result)

        return result

    async def _execute_plan_dispatch(
        self,
        plan: ActionMappingPlan,
        project_key: str,
        timestamp: str,
        action_id: Optional[str],
    ) -> JiraActionResult:
        """Dispatch plan to type-specific executor."""
        if plan.action_type == "create":
            return await self._execute_create(plan, project_key, timestamp, action_id)
        elif plan.action_type == "update":
            return await self._execute_update(plan, timestamp, action_id)
        elif plan.action_type == "transition":
            return await self._execute_transition(plan, timestamp, action_id)
        elif plan.action_type == "flag_blocker":
            return await self._execute_flag_blocker(plan, timestamp, action_id)

        return JiraActionResult(
            outcome="failed",
            action_type=plan.action_type,
            action_id=action_id,
            verified_readback=False,
            error=f"Unsupported action type: {plan.action_type}",
            applied_at=timestamp,
        )

    @staticmethod
    def _flatten_adf_text(value: Any) -> str:
        """Extract plain text from either a string description or an Atlassian ADF dict."""
        if value is None:
            return ""
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            parts: List[str] = []
            text_val = value.get("text")
            if isinstance(text_val, str):
                parts.append(text_val)
            content = value.get("content")
            if isinstance(content, list):
                parts.extend(JiraIssueService._flatten_adf_text(item) for item in content)
            return " ".join(p for p in parts if p)
        if isinstance(value, list):
            return " ".join(JiraIssueService._flatten_adf_text(item) for item in value if item)
        return str(value)

    def _assignee_matches(self, readback_data: Dict[str, Any], expected_account_id: str) -> bool:
        """Check whether read-back assignee data matches the expected Jira accountId/roster user."""
        raw_assignee = find_first_key(readback_data, "assignee")
        if raw_assignee is None:
            return False

        candidates: set[str] = set()
        if isinstance(raw_assignee, str):
            clean = raw_assignee.strip().lower()
            if clean:
                candidates.add(clean)
        elif isinstance(raw_assignee, dict):
            for key in ("accountId", "account_id", "displayName", "display_name", "name", "key", "emailAddress", "email"):
                val = raw_assignee.get(key)
                if val is not None and str(val).strip():
                    candidates.add(str(val).strip().lower())

        if not candidates:
            return False

        expected_clean = expected_account_id.strip().lower()
        if expected_clean in candidates:
            return True

        # Allow displayName/roster lookup fallback when Jira response omits accountId.
        for member_name, mapped_id in self.config.roster_mapping.items():
            if mapped_id and mapped_id.strip().lower() == expected_clean:
                if member_name.strip().lower() in candidates:
                    return True
        return False

    def _verify_expected_fields(
        self,
        plan: ActionMappingPlan,
        readback_data: Optional[Dict[str, Any]],
        *,
        is_update: bool = False,
    ) -> Optional[str]:
        """Verify read-back issue fields match expected values; return mismatch message or None."""
        data = readback_data or {}
        prefix = "Read-back verification mismatch on update" if is_update else "Read-back verification mismatch"

        if "summary" in plan.expected_values and plan.expected_values["summary"]:
            expected_summary = str(plan.expected_values["summary"]).strip()
            readback_summary = find_first_key(data, "summary")
            if not readback_summary or expected_summary.lower() not in str(readback_summary).strip().lower():
                return f"{prefix}: expected summary '{expected_summary}', got '{readback_summary}'."

        if "description" in plan.expected_values and plan.expected_values["description"]:
            expected_desc = str(plan.expected_values["description"]).strip()
            actual_desc = self._flatten_adf_text(find_first_key(data, "description")).strip()
            if not actual_desc or expected_desc.lower() not in actual_desc.lower():
                return f"{prefix}: expected description mismatch."

        expected_assignee = plan.expected_values.get("assignee")
        if expected_assignee:
            if not self._assignee_matches(data, str(expected_assignee)):
                return f"{prefix}: expected assignee '{expected_assignee}' did not match read-back."

        return None

    async def _verify_action_state(
        self,
        plan: ActionMappingPlan,
        project_key: str,
        timestamp: str,
        action_id: Optional[str],
    ) -> Tuple[bool, Optional[JiraActionResult]]:
        """
        Read-before-retry verification: checks Jira state after a timeout to see if write succeeded.
        """
        if plan.action_type == "create":
            expected_summary = plan.expected_values.get("summary", "")
            search_jql = f'project = {project_key} AND summary ~ "{expected_summary}" ORDER BY created DESC'
            res = await self.client.call_tool("jira_search", {"jql": search_jql})
            if res.success:
                issues = find_first_key(res.data, "issues") or []
                if isinstance(issues, list) and issues:
                    found_issue = issues[0]
                    found_key = find_first_key(found_issue, "key")
                    if found_key and self._verify_expected_fields(plan, found_issue, is_update=False) is None:
                        jira_url = f"{self.config.jira_url}/browse/{found_key}" if self.config.jira_url else None
                        return True, JiraActionResult(
                            outcome="success",
                            action_type="create",
                            action_id=action_id,
                            jira_key=found_key,
                            jira_url=jira_url,
                            verified_readback=True,
                            details={"timeout_recovered": True},
                            applied_at=timestamp,
                        )
            return False, None

        elif plan.action_type in {"update", "transition", "flag_blocker"}:
            issue_key = plan.issue_key
            if not issue_key:
                return False, None

            res = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
            if not res.success or not res.data:
                return False, None

            data = res.data

            if plan.action_type == "update":
                if self._verify_expected_fields(plan, data, is_update=True) is None:
                    return True, JiraActionResult(
                        outcome="success",
                        action_type="update",
                        action_id=action_id,
                        jira_key=issue_key,
                        verified_readback=True,
                        details={"timeout_recovered": True},
                        applied_at=timestamp,
                    )

            elif plan.action_type == "transition":
                target = plan.expected_values.get("target_status", "")
                status_obj = find_first_key(data, "status")
                status_name = status_obj.get("name") if isinstance(status_obj, dict) else str(status_obj or "")
                if status_name and status_name.strip().lower() == target.strip().lower():
                    return True, JiraActionResult(
                        outcome="success",
                        action_type="transition",
                        action_id=action_id,
                        jira_key=issue_key,
                        verified_readback=True,
                        details={"timeout_recovered": True},
                        applied_at=timestamp,
                    )

            elif plan.action_type == "flag_blocker":
                labels = find_first_key(data, "labels") or []
                if isinstance(labels, list) and any(str(l).lower() == "blocked" for l in labels):
                    return True, JiraActionResult(
                        outcome="success",
                        action_type="flag_blocker",
                        action_id=action_id,
                        jira_key=issue_key,
                        verified_readback=True,
                        details={"timeout_recovered": True},
                        applied_at=timestamp,
                    )

        return False, None

    async def _execute_create(
        self,
        plan: ActionMappingPlan,
        project_key: str,
        timestamp: str,
        action_id: Optional[str],
    ) -> JiraActionResult:
        """Execute create action and verify via read-back."""
        tool_call = plan.tool_calls[0]
        create_res = await self.client.call_tool(tool_call.tool_name, tool_call.arguments)

        if not create_res.success:
            err = create_res.error_message or create_res.output_text or "jira_create_issue tool call failed."
            safe_code, _ = classify_error(err)
            return JiraActionResult(
                outcome="failed",
                action_type="create",
                action_id=action_id,
                verified_readback=False,
                error=err,
                details={"safe_error_code": safe_code},
                applied_at=timestamp,
            )

        issue_key = self._extract_issue_key(project_key, create_res.data, create_res.output_text)
        if not issue_key:
            return JiraActionResult(
                outcome="failed",
                action_type="create",
                action_id=action_id,
                verified_readback=False,
                error="Jira issue creation succeeded but no issue key was returned.",
                details={"safe_error_code": ERR_INTERNAL_ERROR},
                applied_at=timestamp,
            )

        # Read-back verification
        readback_res = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not readback_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="create",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back verification failed: could not retrieve created issue {issue_key}.",
                details={"safe_error_code": ERR_READBACK_FAILED},
                applied_at=timestamp,
            )

        mismatch = self._verify_expected_fields(plan, readback_res.data, is_update=False)
        if mismatch:
            return JiraActionResult(
                outcome="failed",
                action_type="create",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=mismatch,
                details={"safe_error_code": ERR_READBACK_FAILED},
                applied_at=timestamp,
            )

        jira_url = f"{self.config.jira_url}/browse/{issue_key}" if self.config.jira_url else None
        return JiraActionResult(
            outcome="success",
            action_type="create",
            action_id=action_id,
            jira_key=issue_key,
            jira_url=jira_url,
            verified_readback=True,
            applied_at=timestamp,
        )

    async def _call_update_issue(self, issue_key: str, fields: Dict[str, Any]):
        """Call jira_update_issue with nested `fields` dict and JSON-string fallback."""
        res = await self.client.call_tool(
            "jira_update_issue",
            {"issue_key": issue_key, "fields": fields},
        )
        if not res.success and "valid string" in (res.error_message or ""):
            # Older mcp-atlassian versions require `fields` serialized as a JSON string.
            res = await self.client.call_tool(
                "jira_update_issue",
                {"issue_key": issue_key, "fields": json.dumps(fields)},
            )
        return res

    async def _execute_update(
        self,
        plan: ActionMappingPlan,
        timestamp: str,
        action_id: Optional[str],
    ) -> JiraActionResult:
        """Execute update action and verify via read-back."""
        tool_call = plan.tool_calls[0]
        issue_key = plan.issue_key
        fields = dict(tool_call.arguments.get("fields", {}))

        update_res = await self._call_update_issue(issue_key, fields)
        if not update_res.success:
            err = update_res.error_message or update_res.output_text or "jira_update_issue failed."
            safe_code, _ = classify_error(err)
            return JiraActionResult(
                outcome="failed",
                action_type="update",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=err,
                details={"safe_error_code": safe_code},
                applied_at=timestamp,
            )

        # Read-back verification (PRD Section 9.4: changed fields match)
        readback_res = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not readback_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="update",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back verification failed for updated issue {issue_key}.",
                details={"safe_error_code": ERR_READBACK_FAILED},
                applied_at=timestamp,
            )

        mismatch = self._verify_expected_fields(plan, readback_res.data or {}, is_update=True)
        if mismatch:
            return JiraActionResult(
                outcome="failed",
                action_type="update",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=mismatch,
                details={"safe_error_code": ERR_READBACK_FAILED},
                applied_at=timestamp,
            )

        jira_url = f"{self.config.jira_url}/browse/{issue_key}" if self.config.jira_url else None
        return JiraActionResult(
            outcome="success",
            action_type="update",
            action_id=action_id,
            jira_key=issue_key,
            jira_url=jira_url,
            verified_readback=True,
            applied_at=timestamp,
        )

    async def _execute_transition(
        self,
        plan: ActionMappingPlan,
        timestamp: str,
        action_id: Optional[str],
    ) -> JiraActionResult:
        """Execute two-step transition and verify via read-back."""
        issue_key = plan.issue_key
        target_status = plan.expected_values["target_status"]

        # Step 1: Query transitions
        trans_tool = plan.tool_calls[0]
        get_trans_res = await self.client.call_tool(trans_tool.tool_name, trans_tool.arguments)
        if not get_trans_res.success:
            err = get_trans_res.error_message or "Failed to fetch transitions."
            safe_code, _ = classify_error(err)
            return JiraActionResult(
                outcome="failed",
                action_type="transition",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Failed to fetch transitions for {issue_key}: {err}",
                details={"safe_error_code": safe_code},
                applied_at=timestamp,
            )

        transitions = self._extract_transitions(get_trans_res.data, get_trans_res.output_text)
        transition_id = self._find_matching_transition_id(transitions, target_status)

        if not transition_id:
            available = [t.get("name") for t in transitions if "name" in t]
            return JiraActionResult(
                outcome="failed",
                action_type="transition",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=(
                    f"No transition to '{target_status}' available for {issue_key}. "
                    f"Available transitions: {available}."
                ),
                details={"safe_error_code": ERR_ACTION_NOT_APPROVED},
                applied_at=timestamp,
            )

        # Step 2: Apply transition
        apply_trans_res = await self.client.call_tool(
            "jira_transition_issue",
            {"issue_key": issue_key, "transition_id": transition_id},
        )
        if not apply_trans_res.success:
            err = apply_trans_res.error_message or "Transition failed."
            safe_code, _ = classify_error(err)
            return JiraActionResult(
                outcome="failed",
                action_type="transition",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Failed to transition {issue_key} to {target_status}: {err}",
                details={"safe_error_code": safe_code},
                applied_at=timestamp,
            )

        # Step 3: Read-back verification
        readback_res = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not readback_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="transition",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back failed after transitioning {issue_key}.",
                details={"safe_error_code": ERR_READBACK_FAILED},
                applied_at=timestamp,
            )

        read_status_obj = find_first_key(readback_res.data, "status")
        read_status_name = (
            read_status_obj.get("name") if isinstance(read_status_obj, dict) else str(read_status_obj or "")
        )

        if read_status_name and read_status_name.strip().lower() != target_status.strip().lower():
            return JiraActionResult(
                outcome="failed",
                action_type="transition",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back status mismatch: expected '{target_status}', got '{read_status_name}'.",
                details={"safe_error_code": ERR_READBACK_FAILED},
                applied_at=timestamp,
            )

        jira_url = f"{self.config.jira_url}/browse/{issue_key}" if self.config.jira_url else None
        return JiraActionResult(
            outcome="success",
            action_type="transition",
            action_id=action_id,
            jira_key=issue_key,
            jira_url=jira_url,
            verified_readback=True,
            applied_at=timestamp,
        )

    async def _execute_flag_blocker(
        self,
        plan: ActionMappingPlan,
        timestamp: str,
        action_id: Optional[str],
    ) -> JiraActionResult:
        """Execute blocker flagging and verify via read-back."""
        issue_key = plan.issue_key

        # 1. Add comment
        comment_call = plan.tool_calls[0]
        comm_res = await self.client.call_tool(comment_call.tool_name, comment_call.arguments)
        if not comm_res.success:
            err = comm_res.error_message or "Comment failed."
            safe_code, _ = classify_error(err)
            return JiraActionResult(
                outcome="failed",
                action_type="flag_blocker",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Failed to add blocker comment to {issue_key}: {err}",
                details={"safe_error_code": safe_code},
                applied_at=timestamp,
            )

        # 2. Merge new labels with existing labels so Jira never wipes prior labels
        label_call = plan.tool_calls[1]
        requested_fields = dict(label_call.arguments.get("fields", {}))
        new_labels = list(requested_fields.get("labels", ["blocked"]))

        current_issue_res = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not current_issue_res.success or current_issue_res.data is None:
            return JiraActionResult(
                outcome="failed",
                action_type="flag_blocker",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Could not read the current labels of {issue_key}, so nothing was changed.",
                details={"safe_error_code": ERR_READBACK_FAILED},
                applied_at=timestamp,
            )

        existing_raw = find_first_key(current_issue_res.data, "labels")
        existing_labels = list(existing_raw) if isinstance(existing_raw, list) else []
        merged_labels = existing_labels + [lbl for lbl in new_labels if lbl not in existing_labels]

        label_res = await self._call_update_issue(issue_key, {"labels": merged_labels})
        if not label_res.success:
            err = label_res.error_message or "Label update failed."
            safe_code, _ = classify_error(err)
            return JiraActionResult(
                outcome="failed",
                action_type="flag_blocker",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Failed to set 'blocked' label on {issue_key}: {err}",
                details={"safe_error_code": safe_code},
                applied_at=timestamp,
            )

        # 3. Read-back verification: label present
        readback_res = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not readback_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="flag_blocker",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back verification failed for blocker on {issue_key}.",
                details={"safe_error_code": ERR_READBACK_FAILED},
                applied_at=timestamp,
            )

        labels = find_first_key(readback_res.data, "labels")
        label_present = False
        if isinstance(labels, list):
            label_present = any(str(l).lower() == "blocked" for l in labels)

        if not label_present:
            return JiraActionResult(
                outcome="failed",
                action_type="flag_blocker",
                action_id=action_id,
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back failed: 'blocked' label not found on {issue_key}.",
                details={"safe_error_code": ERR_READBACK_FAILED},
                applied_at=timestamp,
            )

        jira_url = f"{self.config.jira_url}/browse/{issue_key}" if self.config.jira_url else None
        return JiraActionResult(
            outcome="success",
            action_type="flag_blocker",
            action_id=action_id,
            jira_key=issue_key,
            jira_url=jira_url,
            verified_readback=True,
            applied_at=timestamp,
        )
