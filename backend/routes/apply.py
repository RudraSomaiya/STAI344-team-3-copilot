"""Apply Execution Route Handler (PM-124 / PRD §9.3 & §9.4).

Implements POST /api/v1/meetings/{id}/apply:
1. Validates that the meeting exists in SQLite.
2. Checks project allowlist security (TEST only; PM hard-blocked).
3. Fetches approved actions for the meeting.
4. Executes the batch via JiraIssueService.apply_actions() with crash-resilient idempotency.
5. Records per-action results in SQLite and updates action states to 'applied' or 'failed'.
6. Updates overall meeting status and returns PRD-compliant JSON response.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import JSONResponse

from backend.db.models import ActionRecord, MeetingRecord
from backend.db.repository import DarnDatabase
from backend.db.result_store import SqliteActionResultStore
from backend.jira.client import JiraMcpClient
from backend.jira.config import JiraConfig, ProjectNotAllowlistedError
from backend.jira.service import JiraActionResult, JiraIssueService
from backend.schemas.apply import (
    ActionResultItem,
    ApplyResponse,
    ErrorDetail,
    ErrorResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/meetings", tags=["meetings"])


def get_db() -> DarnDatabase:
    """Dependency provider for SQLite database repository."""
    return DarnDatabase()


def get_jira_service(db: DarnDatabase = Depends(get_db)) -> JiraIssueService:
    """Dependency provider for JiraIssueService wired to SQLite idempotency store."""
    cfg = JiraConfig()
    result_store = SqliteActionResultStore(db=db)
    client = JiraMcpClient(config=cfg)
    return JiraIssueService(config=cfg, client=client, result_store=result_store)


@router.post(
    "/{meeting_id}/apply",
    response_model=ApplyResponse,
    status_code=status.HTTP_200_OK,
    responses={
        400: {"model": ErrorResponse, "description": "No approved actions to apply"},
        403: {"model": ErrorResponse, "description": "Project not allowlisted"},
        404: {"model": ErrorResponse, "description": "Meeting not found"},
    },
)
async def apply_meeting_actions(
    meeting_id: str,
    x_request_id: Optional[str] = Header(None, alias="X-Request-ID"),
    db: DarnDatabase = Depends(get_db),
    jira_service: JiraIssueService = Depends(get_jira_service),
) -> Any:
    """Execute all approved, unapplied actions for a meeting against Jira."""
    req_id = x_request_id or f"req_{uuid.uuid4().hex[:8]}"

    # 1. Fetch meeting record from SQLite
    meeting: Optional[MeetingRecord] = db.get_meeting(meeting_id)
    if not meeting:
        logger.warning("[%s] Meeting '%s' not found.", req_id, meeting_id)
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "error": {
                    "code": "MEETING_NOT_FOUND",
                    "message": f"Meeting '{meeting_id}' not found.",
                    "details": [],
                    "request_id": req_id,
                }
            },
        )

    # 2. Security Check: Enforce Project Allowlist (PRD §11)
    try:
        jira_service.config.assert_project_allowed(meeting.project_key)
    except ProjectNotAllowlistedError as exc:
        logger.error("[%s] Project guard rejected '%s': %s", req_id, meeting.project_key, exc)
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "error": {
                    "code": "ERR_PROJECT_NOT_ALLOWLISTED",
                    "message": str(exc),
                    "details": [],
                    "request_id": req_id,
                }
            },
        )

    # 3. Retrieve all actions for this meeting
    all_actions: List[ActionRecord] = db.list_actions_for_meeting(meeting_id)
    approved_actions = [a for a in all_actions if a.state == "approved"]

    # 4. Handle Case: Zero Approved Actions
    if not approved_actions:
        applied_actions = [a for a in all_actions if a.state == "applied"]
        if applied_actions and not any(a.state == "pending" for a in all_actions):
            # All actions were already applied; return stored results idempotently
            stored_results = db.list_results_for_meeting(meeting_id)
            result_items = [
                ActionResultItem(
                    action_id=r.action_id,
                    action_type=next((a.type for a in all_actions if a.id == r.action_id), "unknown"),
                    outcome=r.outcome,
                    jira_key=r.jira_key,
                    jira_url=r.jira_url,
                    verified_readback=True,
                    error=None,
                    applied_at=r.applied_at,
                )
                for r in stored_results
            ]
            return ApplyResponse(
                meeting_id=meeting_id,
                project_key=meeting.project_key,
                total_approved=len(result_items),
                applied_count=sum(1 for r in result_items if r.outcome == "success"),
                failed_count=sum(1 for r in result_items if r.outcome == "failed"),
                results=result_items,
            )

        logger.info("[%s] No approved actions to apply for meeting '%s'.", req_id, meeting_id)
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "error": {
                    "code": "ACTION_NOT_APPROVED",
                    "message": f"No approved actions available to apply for meeting '{meeting_id}'.",
                    "details": [],
                    "request_id": req_id,
                }
            },
        )

    logger.info(
        "[%s] Applying %d approved action(s) for meeting '%s' in project '%s'...",
        req_id,
        len(approved_actions),
        meeting_id,
        meeting.project_key,
    )

    # 5. Execute Approved Actions via JiraIssueService
    # Converts ActionRecords into dicts suitable for apply_actions
    action_dicts = [a.to_dict() for a in approved_actions]
    service_results: List[JiraActionResult] = await jira_service.apply_actions(
        actions=action_dicts,
        project_key=meeting.project_key,
        request_id=req_id,
    )

    # 6. Save Results & Synchronize Action States in SQLite
    response_items: List[ActionResultItem] = []
    applied_count = 0
    failed_count = 0

    for action_rec, res in zip(approved_actions, service_results):
        action_id = action_rec.id
        outcome = res.outcome

        # Persist result into database (save_result also updates action.state to 'applied' or 'failed')
        db.save_result(
            action_id=action_id,
            outcome=outcome,
            jira_key=res.jira_key,
            jira_url=res.jira_url,
            safe_error_code=getattr(res, "safe_error_code", None),
            details=res.error or "Successfully applied",
            applied_at=res.applied_at,
        )

        if outcome == "success":
            applied_count += 1
        else:
            failed_count += 1

        response_items.append(
            ActionResultItem(
                action_id=action_id,
                action_type=action_rec.type,
                outcome=outcome,
                jira_key=res.jira_key,
                jira_url=res.jira_url,
                verified_readback=res.verified_readback,
                error=res.error,
                safe_error_code=getattr(res, "safe_error_code", None),
                applied_at=res.applied_at,
            )
        )

    # 7. Update Overall Meeting Status
    if applied_count > 0:
        db.update_meeting_status(meeting_id, "applied")
    elif failed_count > 0:
        db.update_meeting_status(meeting_id, "failed")

    logger.info(
        "[%s] Completed apply for meeting '%s': %d applied, %d failed.",
        req_id,
        meeting_id,
        applied_count,
        failed_count,
    )

    return ApplyResponse(
        meeting_id=meeting_id,
        project_key=meeting.project_key,
        total_approved=len(approved_actions),
        applied_count=applied_count,
        failed_count=failed_count,
        results=response_items,
    )
