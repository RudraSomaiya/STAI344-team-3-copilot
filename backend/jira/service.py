"""Jira Issue Service.

Implements Jira issue operations through the community mcp-atlassian server:
- Prototype Jira issue creation (PM-91)
- Jira field mapping and multi-action execution (PM-92): create, update, transition, flag_blocker

Enforces:
1. Application-level project write guard (TEST only by default).
2. Omission of assignee parameter for unassigned issues.
3. Read-back verification via jira_get_issue before confirming success.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from backend.jira.client import JiraMcpClient, find_first_key
from backend.jira.config import JiraConfig, ProjectNotAllowlistedError
from backend.jira.mapper import ActionMappingPlan, FieldMappingError, JiraFieldMapper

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
    """Service handling Jira issue lifecycle operations via MCP."""

    def __init__(self, config: JiraConfig, client: JiraMcpClient):
        self.config = config
        self.client = client
        self.mapper = JiraFieldMapper(config=self.config)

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

    async def apply_action(self, action: Any, project_key: str = "TEST") -> JiraActionResult:
        """
        Execute an approved Action proposal against Jira via MCP (PM-92).
        Supports: create, update, transition, flag_blocker.
        Always verifies the write with read-back (jira_get_issue) before confirming success.
        """
        now_iso = datetime.now(timezone.utc).isoformat()

        # Step 1: Map action to MCP tool plan and validate fields
        try:
            plan: ActionMappingPlan = self.mapper.map_action(action, project_key=project_key)
        except (FieldMappingError, ProjectNotAllowlistedError) as exc:
            logger.warning("Field mapping or allowlist rejection: %s", exc)
            return JiraActionResult(
                outcome="failed",
                action_type=getattr(action, "type", "unknown") if hasattr(action, "type") else action.get("type", "unknown"),
                jira_key=getattr(action, "issue_key", None) if hasattr(action, "issue_key") else action.get("issue_key"),
                verified_readback=False,
                error=str(exc),
                applied_at=now_iso,
            )

        # Step 2: Execute based on action type
        if plan.action_type == "create":
            return await self._execute_create(plan, project_key, now_iso)
        elif plan.action_type == "update":
            return await self._execute_update(plan, now_iso)
        elif plan.action_type == "transition":
            return await self._execute_transition(plan, now_iso)
        elif plan.action_type == "flag_blocker":
            return await self._execute_flag_blocker(plan, now_iso)

        return JiraActionResult(
            outcome="failed",
            action_type=plan.action_type,
            verified_readback=False,
            error=f"Unsupported action type: {plan.action_type}",
            applied_at=now_iso,
        )

    async def _execute_create(self, plan: ActionMappingPlan, project_key: str, timestamp: str) -> JiraActionResult:
        """Execute create action and verify via read-back."""
        tool_call = plan.tool_calls[0]
        create_res = await self.client.call_tool(tool_call.tool_name, tool_call.arguments)

        if not create_res.success:
            err = create_res.error_message or create_res.output_text or "jira_create_issue tool call failed."
            return JiraActionResult(
                outcome="failed",
                action_type="create",
                verified_readback=False,
                error=err,
                applied_at=timestamp,
            )

        issue_key = self._extract_issue_key(project_key, create_res.data, create_res.output_text)
        if not issue_key:
            return JiraActionResult(
                outcome="failed",
                action_type="create",
                verified_readback=False,
                error="Jira issue creation succeeded but no issue key was returned.",
                applied_at=timestamp,
            )

        # Read-back verification
        readback_res = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not readback_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="create",
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back verification failed: could not retrieve created issue {issue_key}.",
                applied_at=timestamp,
            )

        readback_summary = find_first_key(readback_res.data, "summary")
        expected_summary = plan.expected_values.get("summary", "")
        if readback_summary and expected_summary.lower() not in str(readback_summary).lower():
            return JiraActionResult(
                outcome="failed",
                action_type="create",
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back verification mismatch: expected summary '{expected_summary}', got '{readback_summary}'.",
                applied_at=timestamp,
            )

        jira_url = f"{self.config.jira_url}/browse/{issue_key}" if self.config.jira_url else None
        return JiraActionResult(
            outcome="success",
            action_type="create",
            jira_key=issue_key,
            jira_url=jira_url,
            verified_readback=True,
            applied_at=timestamp,
        )

    async def _execute_update(self, plan: ActionMappingPlan, timestamp: str) -> JiraActionResult:
        """Execute update action and verify via read-back."""
        tool_call = plan.tool_calls[0]
        issue_key = plan.issue_key

        update_res = await self.client.call_tool(tool_call.tool_name, tool_call.arguments)
        if not update_res.success:
            err = update_res.error_message or update_res.output_text or "jira_update_issue failed."
            return JiraActionResult(
                outcome="failed",
                action_type="update",
                jira_key=issue_key,
                verified_readback=False,
                error=err,
                applied_at=timestamp,
            )

        # Read-back verification (PRD Section 9.4: changed fields match)
        readback_res = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not readback_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="update",
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back verification failed for updated issue {issue_key}.",
                applied_at=timestamp,
            )

        readback_data = readback_res.data or {}
        if "summary" in plan.expected_values:
            read_summary = find_first_key(readback_data, "summary")
            if read_summary and plan.expected_values["summary"].lower() not in str(read_summary).lower():
                return JiraActionResult(
                    outcome="failed",
                    action_type="update",
                    jira_key=issue_key,
                    verified_readback=False,
                    error=f"Read-back summary mismatch on update: expected '{plan.expected_values['summary']}'.",
                    applied_at=timestamp,
                )

        jira_url = f"{self.config.jira_url}/browse/{issue_key}" if self.config.jira_url else None
        return JiraActionResult(
            outcome="success",
            action_type="update",
            jira_key=issue_key,
            jira_url=jira_url,
            verified_readback=True,
            applied_at=timestamp,
        )

    async def _execute_transition(self, plan: ActionMappingPlan, timestamp: str) -> JiraActionResult:
        """
        Execute two-step transition:
        1. jira_get_transitions to find the matching transition ID.
        2. jira_transition_issue with that ID.
        3. Read-back verification (jira_get_issue) to confirm target status.
        """
        issue_key = plan.issue_key
        target_status = plan.expected_values["target_status"]

        # Step 1: Query transitions
        trans_tool = plan.tool_calls[0]
        get_trans_res = await self.client.call_tool(trans_tool.tool_name, trans_tool.arguments)
        if not get_trans_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="transition",
                jira_key=issue_key,
                verified_readback=False,
                error=f"Failed to fetch transitions for {issue_key}: {get_trans_res.error_message}",
                applied_at=timestamp,
            )

        transitions = self._extract_transitions(get_trans_res.data, get_trans_res.output_text)
        transition_id = self._find_matching_transition_id(transitions, target_status)

        if not transition_id:
            available = [t.get("name") for t in transitions if "name" in t]
            return JiraActionResult(
                outcome="failed",
                action_type="transition",
                jira_key=issue_key,
                verified_readback=False,
                error=(
                    f"No transition to '{target_status}' available for {issue_key}. "
                    f"Available transitions: {available}."
                ),
                applied_at=timestamp,
            )

        # Step 2: Apply transition
        apply_trans_res = await self.client.call_tool(
            "jira_transition_issue",
            {"issue_key": issue_key, "transition_id": transition_id},
        )
        if not apply_trans_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="transition",
                jira_key=issue_key,
                verified_readback=False,
                error=f"Failed to transition {issue_key} to {target_status}: {apply_trans_res.error_message}",
                applied_at=timestamp,
            )

        # Step 3: Read-back verification (PRD Section 9.4: status matches)
        readback_res = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not readback_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="transition",
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back failed after transitioning {issue_key}.",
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
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back status mismatch: expected '{target_status}', got '{read_status_name}'.",
                applied_at=timestamp,
            )

        jira_url = f"{self.config.jira_url}/browse/{issue_key}" if self.config.jira_url else None
        return JiraActionResult(
            outcome="success",
            action_type="transition",
            jira_key=issue_key,
            jira_url=jira_url,
            verified_readback=True,
            applied_at=timestamp,
        )

    async def _execute_flag_blocker(self, plan: ActionMappingPlan, timestamp: str) -> JiraActionResult:
        """
        Execute blocker flagging per PRD Section 7.1 & 9.4:
        1. jira_add_comment ('Blocked: <blocker>')
        2. jira_update_issue (label 'blocked')
        3. Read-back verification: label 'blocked' present
        """
        issue_key = plan.issue_key

        # 1. Add comment
        comment_call = plan.tool_calls[0]
        comm_res = await self.client.call_tool(comment_call.tool_name, comment_call.arguments)
        if not comm_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="flag_blocker",
                jira_key=issue_key,
                verified_readback=False,
                error=f"Failed to add blocker comment to {issue_key}: {comm_res.error_message}",
                applied_at=timestamp,
            )

        # 2. Update issue with 'blocked' label
        label_call = plan.tool_calls[1]
        label_res = await self.client.call_tool(label_call.tool_name, label_call.arguments)
        if not label_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="flag_blocker",
                jira_key=issue_key,
                verified_readback=False,
                error=f"Failed to set 'blocked' label on {issue_key}: {label_res.error_message}",
                applied_at=timestamp,
            )

        # 3. Read-back verification: label present
        readback_res = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not readback_res.success:
            return JiraActionResult(
                outcome="failed",
                action_type="flag_blocker",
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back verification failed for blocker on {issue_key}.",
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
                jira_key=issue_key,
                verified_readback=False,
                error=f"Read-back failed: 'blocked' label not found on {issue_key}.",
                applied_at=timestamp,
            )

        jira_url = f"{self.config.jira_url}/browse/{issue_key}" if self.config.jira_url else None
        return JiraActionResult(
            outcome="success",
            action_type="flag_blocker",
            jira_key=issue_key,
            jira_url=jira_url,
            verified_readback=True,
            applied_at=timestamp,
        )
