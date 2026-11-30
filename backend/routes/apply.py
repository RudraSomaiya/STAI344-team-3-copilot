import asyncio
import uuid
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException

from backend import store
from backend.jira.service import JiraIssueService
from backend.schemas.apply import ActionResultItem, ApplyResponse
from backend.services.jira_gateway import get_jira_service

router = APIRouter(tags=["apply"])

_locks: Dict[str, asyncio.Lock] = {}  # one apply at a time per meeting, so nothing runs twice


@router.post("/meetings/{meeting_id}/apply", response_model=ApplyResponse)
async def apply_meeting(meeting_id: str, service: JiraIssueService = Depends(get_jira_service)):
    """Apply every approved action that has not been applied yet (PRD section 9.4).

    Only approved actions are sent. One failure does not stop the others. A second call
    returns the stored results and runs nothing again, even after a restart.
    """
    db = store.get_db()
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    if meeting.status not in ("ready", "applied"):
        raise HTTPException(status_code=409, detail=f"A {meeting.status} meeting cannot be applied")

    async with _locks.setdefault(meeting_id, asyncio.Lock()):
        approved = [a for a in db.list_actions_for_meeting(meeting_id) if a.state == "approved"]

        if approved:
            outcomes = await service.apply_actions(
                [a.to_dict() for a in approved], project_key=meeting.project_key,
                request_id=f"req_{uuid.uuid4().hex[:8]}")
            for action, res in zip(approved, outcomes):
                # A success is saved by the service itself. A failure is not, so we save it here.
                if res.outcome == "success" and db.get_result(action.id) is not None:
                    db.update_action_state(action.id, "applied")  # also fixes a state lost in a crash
                    continue
                db.save_result(
                    action.id, res.outcome, jira_key=res.jira_key, jira_url=res.jira_url,
                    safe_error_code=(res.details or {}).get("safe_error_code"),
                    details={"action_type": action.type, "error": res.error,
                             "verified_readback": res.verified_readback},
                    applied_at=res.applied_at or None)

        records = db.list_actions_for_meeting(meeting_id)
        results = [store.result_view(r, next((a.type for a in records if a.id == r.action_id), "unknown"))
                   for r in db.list_results_for_meeting(meeting_id)]
        waiting = any(a.state in ("pending", "approved") for a in records)
        if any(a.state == "applied" for a in records) and not waiting:
            db.update_meeting_status(meeting_id, "applied")

    if not results:
        raise HTTPException(status_code=400, detail={
            "code": "ACTION_NOT_APPROVED", "message": "There are no approved actions to apply."})
    items = [ActionResultItem(**r) for r in results]
    return ApplyResponse(
        meeting_id=meeting_id, project_key=meeting.project_key, total_approved=len(items),
        applied_count=sum(1 for r in items if r.outcome == "success"),
        failed_count=sum(1 for r in items if r.outcome == "failed"), results=items)
