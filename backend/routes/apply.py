import asyncio
import uuid
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException

from backend import store
from backend.jira.service import JiraIssueService
from backend.schemas.meeting import ApplyResponse
from backend.services.jira_gateway import get_jira_service

router = APIRouter(tags=["apply"])

_locks: Dict[int, asyncio.Lock] = {}  # one apply at a time per meeting, so nothing runs twice


def _result_record(action_id: int, res) -> dict:
    ok = res.outcome == "success"
    return {
        "action_id": action_id,
        "outcome": "success" if ok else "failed",
        "jira_key": res.jira_key,
        "jira_url": res.jira_url,
        "error_code": None if ok else (res.details or {}).get("safe_error_code"),
        "message": None if ok else (res.error or "")[:300] or None,
    }


@router.post("/meetings/{meeting_id}/apply", response_model=ApplyResponse)
async def apply_meeting(meeting_id: int, service: JiraIssueService = Depends(get_jira_service)):
    """Apply every approved action that has not been applied yet (PRD section 9.4).

    Only approved actions are sent. One failure does not stop the others. A second call
    returns the stored results and runs nothing again.
    """
    meeting = store.meetings_db.get(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    if meeting["status"] not in ("ready", "applied"):
        raise HTTPException(status_code=409,
                            detail=f"A {meeting['status']} meeting cannot be applied")

    async with _locks.setdefault(meeting_id, asyncio.Lock()):
        mine = [a for a in store.actions_db.values() if a["meeting_id"] == meeting_id]
        approved = [a for a in mine if a["state"] == "approved"]

        if approved:
            payload = [{**a, "id": str(a["id"])} for a in approved]
            outcomes = await service.apply_actions(
                payload, project_key=meeting["project_key"],
                request_id=f"req_{uuid.uuid4().hex[:8]}")
            for action, res in zip(approved, outcomes):
                store.results_db[action["id"]] = _result_record(action["id"], res)
                action["state"] = "applied" if res.outcome == "success" else "failed"

        results = [store.results_db[a["id"]] for a in mine if a["id"] in store.results_db]
        waiting = any(a["state"] in ("pending", "approved") for a in mine)
        if any(a["state"] == "applied" for a in mine) and not waiting:
            meeting["status"] = "applied"

    if not results:
        raise HTTPException(status_code=409, detail={
            "code": "ACTION_NOT_APPROVED", "message": "There are no approved actions to apply."})
    return {"meeting_id": meeting_id, "status": meeting["status"], "results": results}
