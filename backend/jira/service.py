"""Jira Issue Service.

Implements Jira issue creation prototype (PM-91) through the community mcp-atlassian server.
Enforces:
1. Application-level project write guard (TEST only by default).
2. Omission of assignee parameter for unassigned issues.
3. Read-back verification via jira_get_issue before confirming success.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from backend.jira.client import JiraMcpClient, find_first_key
from backend.jira.config import JiraConfig, ProjectNotAllowlistedError

logger = logging.getLogger(__name__)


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

    async def create_issue(
        self,
        project_key: str,
        summary: str,
        description: Optional[str] = None,
        assignee: Optional[str] = None,
    ) -> JiraCreateResult:
        """
        Create a new Jira issue of type 'Task' with application-level guard and read-back verification.

        Parameters:
            project_key: Key of the target Jira project (must be allowlisted).
            summary: Title of the issue (required).
            description: Optional detailed description.
            assignee: Jira account ID (if None or empty, issue is created unassigned).
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        clean_project = (project_key or "").strip().upper()

        # Step 1: Application-level project guard
        if not self.config.is_project_allowed(clean_project):
            error_msg = (
                f"Write refused: Project '{project_key}' is not on the allowlist "
                f"({', '.join(self.config.allowlisted_projects)})."
            )
            logger.warning(error_msg)
            return JiraCreateResult(
                outcome="failed",
                summary=summary,
                verified_readback=False,
                error=error_msg,
                created_at=now_iso,
            )

        # Step 2: Validate summary
        clean_summary = (summary or "").strip()
        if not clean_summary:
            return JiraCreateResult(
                outcome="failed",
                summary="",
                verified_readback=False,
                error="Issue summary cannot be empty.",
                created_at=now_iso,
            )

        # Step 3: Build tool arguments for jira_create_issue
        # Issue type is always 'Task' per PRD Section 6 & 9.4
        tool_args: Dict[str, Any] = {
            "project_key": clean_project,
            "summary": clean_summary,
            "issue_type": "Task",
        }

        if description and description.strip():
            tool_args["description"] = description.strip()

        # Unassigned handling: if assignee is empty or None, OMIT the assignee key
        # to prevent sending null/None which causes schema errors in MCP/Jira.
        if assignee and assignee.strip():
            tool_args["assignee"] = assignee.strip()

        # Step 4: Execute create issue tool via MCP
        create_result = await self.client.call_tool("jira_create_issue", tool_args)
        if not create_result.success:
            error_msg = create_result.error_message or create_result.output_text or "Jira MCP create call failed."
            logger.error("Failed to create Jira issue: %s", error_msg)
            return JiraCreateResult(
                outcome="failed",
                summary=clean_summary,
                verified_readback=False,
                error=error_msg,
                created_at=now_iso,
            )

        # Step 5: Extract the created issue key
        issue_key = self._extract_issue_key(
            clean_project, create_result.data, create_result.output_text
        )
        if not issue_key:
            return JiraCreateResult(
                outcome="failed",
                summary=clean_summary,
                verified_readback=False,
                error="Jira issue creation succeeded but no issue key was returned.",
                created_at=now_iso,
            )

        # Step 6: Read-back Verification (PRD Section 9.4)
        # Read the issue back directly from Jira through MCP to confirm the write succeeded.
        readback_result = await self.client.call_tool("jira_get_issue", {"issue_key": issue_key})
        if not readback_result.success:
            logger.error("Read-back verification failed for %s: %s", issue_key, readback_result.error_message)
            return JiraCreateResult(
                outcome="failed",
                jira_key=issue_key,
                summary=clean_summary,
                verified_readback=False,
                error=f"Read-back verification failed: could not retrieve created issue {issue_key}.",
                created_at=now_iso,
            )

        readback_data = readback_result.data or {}
        readback_summary = find_first_key(readback_data, "summary")

        # Verify summary matches
        if readback_summary and clean_summary.lower() not in str(readback_summary).lower():
            return JiraCreateResult(
                outcome="failed",
                jira_key=issue_key,
                summary=clean_summary,
                verified_readback=False,
                error=f"Read-back verification mismatch: expected summary '{clean_summary}', got '{readback_summary}'.",
                created_at=now_iso,
            )

        # Build Jira URL if base URL is configured
        jira_url = f"{self.config.jira_url}/browse/{issue_key}" if self.config.jira_url else None

        return JiraCreateResult(
            outcome="success",
            jira_key=issue_key,
            jira_url=jira_url,
            summary=clean_summary,
            verified_readback=True,
            created_at=now_iso,
        )
