"""Jira Field Mapper (PM-92).

Translates approved Action proposals into Jira MCP tool calls per PRD Section 6, 7.1, and 9.4.
Enforces:
1. Strict project allowlist checking (TEST only by default).
2. Team roster name to Jira account ID resolution.
3. Parameter omission for unassigned tickets.
4. Explicit exclusion of future-scope fields (no due dates, priorities, or dependencies).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Union

from backend.jira.config import JiraConfig, ProjectNotAllowlistedError

logger = logging.getLogger(__name__)

VALID_ACTION_TYPES: Set[str] = {"create", "update", "transition", "flag_blocker"}
VALID_TRANSITION_STATUSES: Set[str] = {"To Do", "In Progress", "In Review", "Done"}


class FieldMappingError(ValueError):
    """Raised when an Action proposal contains invalid, missing, or disallowed fields."""


@dataclass
class MappedToolCall:
    """Represents a single planned MCP tool invocation."""
    tool_name: str
    arguments: Dict[str, Any]


@dataclass
class ActionMappingPlan:
    """The complete mapping plan for an approved Action."""
    action_type: str
    issue_key: Optional[str]
    tool_calls: List[MappedToolCall] = field(default_factory=list)
    verification_type: str = "summary"  # "summary" | "fields" | "status" | "blocker"
    expected_values: Dict[str, Any] = field(default_factory=dict)


class JiraFieldMapper:
    """Maps domain Action objects to Jira MCP tool parameters."""

    def __init__(self, config: JiraConfig):
        self.config = config

    def _normalize_name(self, name: str) -> str:
        return re.sub(r"\s+", " ", (name or "").strip().lower())

    def resolve_assignee(self, assignee_name: Optional[str]) -> Optional[str]:
        """
        Resolve a meeting attendee name to a configured Jira account ID.

        - If assignee_name is None or empty: returns None (unassigned).
        - If assignee_name is already a valid Jira account ID: returns it directly.
        - If assignee_name is on the team roster and has an accountId configured: returns accountId.
        - If assignee_name is on the team roster but has None configured (placeholder): returns None.
        - If assignee_name is not on the roster: raises FieldMappingError.
        """
        if not assignee_name or not assignee_name.strip():
            return None

        clean_name = self._normalize_name(assignee_name)
        roster = self.config.roster_mapping

        # If already an accountId present in roster values or matching Jira Cloud accountId format
        for member_name, account_id in roster.items():
            if account_id and (assignee_name.strip() == account_id or clean_name == self._normalize_name(account_id)):
                return account_id

        if re.match(r"^\d{5,}:[a-zA-Z0-9_-]+$", assignee_name.strip()):
            return assignee_name.strip()

        # 1. Exact match on roster name (case-insensitive)
        for member_name, account_id in roster.items():
            if self._normalize_name(member_name) == clean_name:
                return account_id

        # 2. First-name match (e.g. "Dakshya" -> "Dakshya Hegde")
        first_word = clean_name.split()[0]
        for member_name, account_id in roster.items():
            if self._normalize_name(member_name).split()[0] == first_word:
                return account_id

        raise FieldMappingError(
            f"Assignee '{assignee_name}' is not recognized on the team roster "
            f"({', '.join(roster.keys())})."
        )

    def extract_project_from_key(self, issue_key: str) -> str:
        """Extract and validate the project key from an issue key like 'TEST-123'."""
        if not issue_key or "-" not in issue_key:
            raise FieldMappingError(f"Invalid Jira issue key format: '{issue_key}'. Expected format like 'TEST-123'.")
        project_part = issue_key.split("-")[0].strip().upper()
        if not project_part:
            raise FieldMappingError(f"Could not extract project from issue key '{issue_key}'.")
        return project_part

    def _check_future_scope_fields(self, action_dict: Dict[str, Any]) -> None:
        """Reject or warn if future-scope fields (due dates, priorities, dependencies) are passed."""
        if action_dict.get("due_date"):
            raise FieldMappingError(
                "Field 'due_date' is explicitly future scope (PRD Section 4.2) and is not supported in PM-92."
            )
        if action_dict.get("priority"):
            raise FieldMappingError(
                "Field 'priority' is explicitly future scope (PRD Section 4.2) and is not supported in PM-92."
            )
        if action_dict.get("dependencies"):
            raise FieldMappingError(
                "Field 'dependencies' is explicitly future scope (PRD Section 4.2) and is not supported in PM-92."
            )

    def _to_dict(self, action: Any) -> Dict[str, Any]:
        """Convert a Pydantic Action or plain dictionary into a normalized dictionary."""
        if hasattr(action, "model_dump"):
            return action.model_dump()
        if isinstance(action, dict):
            return dict(action)
        raise FieldMappingError(f"Unsupported action object type: {type(action)}")

    def map_create(self, action_dict: Dict[str, Any], project_key: str = "TEST") -> ActionMappingPlan:
        """
        Map a 'create' action to jira_create_issue.
        Omits assignee argument entirely if unassigned.
        """
        target_project = (project_key or "TEST").strip().upper()
        self.config.assert_project_allowed(target_project)

        summary = (action_dict.get("summary") or "").strip()
        if not summary:
            raise FieldMappingError("Issue summary cannot be empty.")

        description = (action_dict.get("description") or "").strip()
        raw_assignee = action_dict.get("assignee")
        account_id = self.resolve_assignee(raw_assignee)

        tool_args: Dict[str, Any] = {
            "project_key": target_project,
            "summary": summary,
            "issue_type": "Task",
        }
        if description:
            tool_args["description"] = description
        if account_id:
            tool_args["assignee"] = account_id

        return ActionMappingPlan(
            action_type="create",
            issue_key=None,
            tool_calls=[MappedToolCall(tool_name="jira_create_issue", arguments=tool_args)],
            verification_type="summary",
            expected_values={
                "project_key": target_project,
                "summary": summary,
                "assignee": account_id,
            },
        )

    def map_update(self, action_dict: Dict[str, Any]) -> ActionMappingPlan:
        """
        Map an 'update' action to jira_update_issue.
        Updates only changed fields (summary, description, assignee).
        """
        issue_key = (action_dict.get("issue_key") or "").strip().upper()
        if not issue_key:
            raise FieldMappingError("Update action must have an existing issue_key.")

        project_key = self.extract_project_from_key(issue_key)
        self.config.assert_project_allowed(project_key)

        fields: Dict[str, Any] = {}
        expected: Dict[str, Any] = {"issue_key": issue_key}

        summary = action_dict.get("summary")
        if summary is not None and str(summary).strip():
            clean_sum = str(summary).strip()
            fields["summary"] = clean_sum
            expected["summary"] = clean_sum

        description = action_dict.get("description")
        if description is not None and str(description).strip():
            clean_desc = str(description).strip()
            fields["description"] = clean_desc
            expected["description"] = clean_desc

        if "assignee" in action_dict and action_dict["assignee"] is not None:
            account_id = self.resolve_assignee(action_dict["assignee"])
            if account_id:
                fields["assignee"] = account_id
                expected["assignee"] = account_id

        # Must have at least one field to update
        if not fields:
            raise FieldMappingError(
                f"Update action for {issue_key} specifies no changed fields (summary, description, or assignee)."
            )

        update_args: Dict[str, Any] = {"issue_key": issue_key, "fields": fields}

        return ActionMappingPlan(
            action_type="update",
            issue_key=issue_key,
            tool_calls=[MappedToolCall(tool_name="jira_update_issue", arguments=update_args)],
            verification_type="fields",
            expected_values=expected,
        )

    def map_transition(self, action_dict: Dict[str, Any]) -> ActionMappingPlan:
        """
        Map a 'transition' action.
        Requires issue_key and a valid target_status ('To Do', 'In Progress', 'In Review', 'Done').
        First tool discovers transition IDs; second tool applies the transition.
        """
        issue_key = (action_dict.get("issue_key") or "").strip().upper()
        if not issue_key:
            raise FieldMappingError("Transition action must have an existing issue_key.")

        project_key = self.extract_project_from_key(issue_key)
        self.config.assert_project_allowed(project_key)

        target_status = (action_dict.get("target_status") or "").strip()
        if target_status not in VALID_TRANSITION_STATUSES:
            raise FieldMappingError(
                f"Invalid target_status '{target_status}'. Must be one of {sorted(VALID_TRANSITION_STATUSES)}."
            )

        return ActionMappingPlan(
            action_type="transition",
            issue_key=issue_key,
            tool_calls=[
                # Step 1: Query transitions via jira_get_transitions
                MappedToolCall(
                    tool_name="jira_get_transitions",
                    arguments={"issue_key": issue_key},
                ),
            ],
            verification_type="status",
            expected_values={"issue_key": issue_key, "target_status": target_status},
        )

    def map_flag_blocker(self, action_dict: Dict[str, Any]) -> ActionMappingPlan:
        """
        Map a 'flag_blocker' action per PRD Section 7.1 & 9.4:
        1. Add comment 'Blocked: <blocker>' via jira_add_comment
        2. Set label 'blocked' via jira_update_issue
        """
        issue_key = (action_dict.get("issue_key") or "").strip().upper()
        if not issue_key:
            raise FieldMappingError("flag_blocker action must have an existing issue_key.")

        project_key = self.extract_project_from_key(issue_key)
        self.config.assert_project_allowed(project_key)

        blocker = (action_dict.get("blocker") or "").strip()
        if not blocker:
            raise FieldMappingError("flag_blocker action must state what blocks the work.")

        comment_text = f"Blocked: {blocker}"

        return ActionMappingPlan(
            action_type="flag_blocker",
            issue_key=issue_key,
            tool_calls=[
                MappedToolCall(
                    tool_name="jira_add_comment",
                    arguments={"issue_key": issue_key, "comment": comment_text},
                ),
                MappedToolCall(
                    tool_name="jira_update_issue",
                    arguments={"issue_key": issue_key, "fields": {"labels": ["blocked"]}},
                ),
            ],
            verification_type="blocker",
            expected_values={
                "issue_key": issue_key,
                "blocker": blocker,
                "expected_comment": comment_text,
                "expected_label": "blocked",
            },
        )

    def map_action(self, action: Any, project_key: str = "TEST") -> ActionMappingPlan:
        """
        Validate and map an approved Action into an ActionMappingPlan.
        Dispatches to type-specific mapping methods.
        """
        action_dict = self._to_dict(action)
        self._check_future_scope_fields(action_dict)

        action_type = (action_dict.get("type") or "").strip()
        if action_type not in VALID_ACTION_TYPES:
            raise FieldMappingError(
                f"Unsupported action type '{action_type}'. Must be one of {sorted(VALID_ACTION_TYPES)}."
            )

        if action_type == "create":
            return self.map_create(action_dict, project_key=project_key)
        elif action_type == "update":
            return self.map_update(action_dict)
        elif action_type == "transition":
            return self.map_transition(action_dict)
        elif action_type == "flag_blocker":
            return self.map_flag_blocker(action_dict)

        raise FieldMappingError(f"Unhandled action type '{action_type}'.")
