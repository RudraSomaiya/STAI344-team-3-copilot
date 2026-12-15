"""Jira Open-Ticket Snapshot Service (PM-123).

Queries active/open issues from Jira via MCP (`jira_search`) for a given project,
normalizes them into the canonical PRD §7.2 format required by the AI/ML layer
(`core/actions.py`), and enforces project allowlist security guards.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional

from backend.jira.client import JiraMcpClient, parse_json_safely
from backend.jira.config import JiraConfig, ProjectNotAllowlistedError
from backend.jira.logging import AuditTimer, JiraAuditLogger

logger = logging.getLogger(__name__)


class SnapshotError(Exception):
    """Raised when fetching or parsing the Jira open-ticket snapshot fails."""
    pass


def normalize_assignee(
    raw_assignee: Any,
    roster_map: Optional[Dict[str, str]] = None,
) -> Optional[str]:
    """Normalize assignee representation to a human-readable name from the roster.

    Handles:
    - Dict with 'displayName', 'name', or 'accountId'
    - Direct string (name or accountId)
    - Reverse lookup from accountId -> team member name if roster_map is provided
    - None or empty string -> returns None (unassigned)
    """
    if not raw_assignee:
        return None

    candidate: Optional[str] = None

    if isinstance(raw_assignee, dict):
        candidate = (
            raw_assignee.get("displayName")
            or raw_assignee.get("display_name")
            or raw_assignee.get("name")
            or raw_assignee.get("accountId")
            or raw_assignee.get("account_id")
        )
    elif isinstance(raw_assignee, str):
        candidate = raw_assignee.strip() or None

    if not candidate:
        return None

    # Reverse-lookup account ID to human name if roster_map is available
    if roster_map:
        for name, account_id in roster_map.items():
            if candidate == account_id:
                return name
            # Also case-insensitive match on full name
            if candidate.lower() == name.lower():
                return name

    return candidate


def normalize_issue(
    raw_issue: Dict[str, Any],
    roster_map: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Normalize a raw Jira issue dict into the canonical PRD §7.2 format.

    Canonical format expected by core/actions.py:
    {
        "key": "TEST-10",
        "status": "In Progress",
        "summary": "Implement feature X",
        "assignee": "Dakshya Hegde"  # or None
    }
    """
    if not isinstance(raw_issue, dict):
        return None

    key = raw_issue.get("key")
    if not key or not isinstance(key, str):
        return None

    # Jira REST API nests data under 'fields', but simplified tools might flatten it
    fields = raw_issue.get("fields") if isinstance(raw_issue.get("fields"), dict) else raw_issue

    # 1. Summary
    summary = str(fields.get("summary") or raw_issue.get("summary") or "").strip()

    # 2. Status
    raw_status = fields.get("status") or raw_issue.get("status")
    status_name = "To Do"
    status_category_key = None

    if isinstance(raw_status, dict):
        status_name = raw_status.get("name") or "To Do"
        category = raw_status.get("statusCategory")
        if isinstance(category, dict):
            status_category_key = category.get("key") or category.get("name")
    elif isinstance(raw_status, str):
        status_name = raw_status.strip() or "To Do"

    # Strict Done check: filter out closed/resolved/done issues
    if status_category_key and status_category_key.lower() in ("done", "complete", "closed"):
        return None
    if status_name.lower() in ("done", "closed", "resolved", "complete"):
        return None

    # 3. Assignee
    raw_assignee = fields.get("assignee") if "assignee" in fields else raw_issue.get("assignee")
    assignee = normalize_assignee(raw_assignee, roster_map=roster_map)

    return {
        "key": key.strip().upper(),
        "status": status_name,
        "summary": summary,
        "assignee": assignee,
    }


async def get_open_tickets(
    project_key: str,
    client: JiraMcpClient,
    config: Optional[JiraConfig] = None,
    audit_logger: Optional[JiraAuditLogger] = None,
    max_results: int = 50,
    raise_on_error: bool = False,
) -> List[Dict[str, Any]]:
    """Fetch open/active tickets for a Jira project in canonical PRD §7.2 format.

    Executes JQL via the MCP `jira_search` tool:
      `project = '{project_key}' AND statusCategory != Done ORDER BY updated DESC`

    Guards:
    - Enforces project allowlist (PM is hard-blocked, TEST is allowed).
    - Redacts sensitive info in audit logging.
    - Normalizes results for core/actions.py.

    Args:
        project_key: Jira project key (e.g., 'TEST').
        client: Active JiraMcpClient instance.
        config: Optional JiraConfig (uses client.config if omitted).
        audit_logger: Optional JiraAuditLogger for compliance logging.
        max_results: Max tickets to retrieve (default 50).
        raise_on_error: If True, raises SnapshotError on failure; if False, returns [].

    Returns:
        List of dicts matching PRD §7.2: [{'key': ..., 'status': ..., 'summary': ..., 'assignee': ...}]
    """
    cfg = config or getattr(client, "config", None)
    clean_project = project_key.strip().upper()

    # Security check: Enforce project allowlist
    if cfg:
        cfg.assert_project_allowed(clean_project)
    elif clean_project != "TEST":
        # Fallback security guard if config is not passed
        raise ProjectNotAllowlistedError(
            f"Project '{clean_project}' is not in the default allowlisted projects list."
        )

    roster_map = getattr(cfg, "roster_mapping", None) if cfg else None
    req_id = f"snap_{uuid.uuid4().hex[:8]}"

    # JQL: Query open tickets (excluding Done)
    jql = f"project = '{clean_project}' AND statusCategory != Done ORDER BY updated DESC"
    arguments: Dict[str, Any] = {
        "jql": jql,
        "fields": "key,summary,status,assignee",
        "limit": max_results,
    }

    timer = AuditTimer()
    timer.start()

    try:
        tool_result = await client.call_tool("jira_search", arguments)
        timer.stop()

        if not tool_result.success:
            err_msg = f"MCP search failed for project '{clean_project}': {tool_result.error_message}"
            logger.warning(err_msg)
            if audit_logger:
                audit_logger.log_event(
                    request_id=req_id,
                    action_type="snapshot",
                    outcome="failed",
                    duration_ms=timer.duration_ms,
                    tool_name="jira_search",
                    message=err_msg,
                    details={"error": tool_result.error_message, "project": clean_project},
                )
            if raise_on_error:
                raise SnapshotError(err_msg)
            return []

        # Parse issues from tool result data or output text
        issues_raw: Optional[List[Any]] = None
        if tool_result.data is not None:
            if isinstance(tool_result.data, dict):
                if "issues" in tool_result.data:
                    issues_raw = tool_result.data.get("issues", [])
                elif isinstance(tool_result.data.get("values"), list):
                    issues_raw = tool_result.data.get("values", [])
                else:
                    issues_raw = []
            elif isinstance(tool_result.data, list):
                issues_raw = tool_result.data

        if issues_raw is None and tool_result.output_text:
            parsed = parse_json_safely(tool_result.output_text)
            if isinstance(parsed, dict) and ("issues" in parsed or "values" in parsed):
                issues_raw = parsed.get("issues") or parsed.get("values") or []
            elif isinstance(parsed, list):
                issues_raw = parsed
            elif tool_result.output_text.strip():
                err_msg = f"MCP search returned unparseable output for project '{clean_project}'."
                logger.warning(err_msg)
                if audit_logger:
                    audit_logger.log_event(
                        request_id=req_id,
                        action_type="snapshot",
                        outcome="failed",
                        duration_ms=timer.duration_ms,
                        tool_name="jira_search",
                        message=err_msg,
                        details={"project": clean_project},
                    )
                if raise_on_error:
                    raise SnapshotError(err_msg)
                return []

        issues_raw = issues_raw or []

        # Normalize and filter
        normalized_tickets: List[Dict[str, Any]] = []
        for raw in issues_raw:
            norm = normalize_issue(raw, roster_map=roster_map)
            if norm:
                normalized_tickets.append(norm)

        logger.info(
            "Retrieved %d open tickets for project '%s'",
            len(normalized_tickets),
            clean_project,
        )

        if audit_logger:
            audit_logger.log_event(
                request_id=req_id,
                action_type="snapshot",
                outcome="success",
                duration_ms=timer.duration_ms,
                tool_name="jira_search",
                message=f"Retrieved {len(normalized_tickets)} open tickets",
                details={
                    "count": len(normalized_tickets),
                    "keys": [t["key"] for t in normalized_tickets],
                },
            )

        return normalized_tickets

    except ProjectNotAllowlistedError:
        raise
    except Exception as exc:
        timer.stop()
        logger.error("Unexpected error retrieving Jira snapshot for '%s': %s", clean_project, exc)
        if audit_logger:
            audit_logger.log_event(
                request_id=req_id,
                action_type="snapshot",
                outcome="failed",
                duration_ms=timer.duration_ms,
                tool_name="jira_search",
                message=str(exc),
                details={"error": str(exc)},
            )
        if raise_on_error:
            raise SnapshotError(f"Unexpected error retrieving Jira snapshot: {exc}") from exc
        return []
