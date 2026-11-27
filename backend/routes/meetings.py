from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from backend import store
from backend.mock_ai import generate_mock_plan
from backend.rules import ALLOWED_PROJECTS, check_action
from backend.schemas.action import Action
from backend.schemas.meeting import (MeetingAccepted, MeetingCreate, MeetingDetail,
                                     MeetingHistoryItem)

router = APIRouter(tags=["meetings"])


@router.post("/meetings", status_code=202, response_model=MeetingAccepted)
def submit_meeting(meeting: MeetingCreate):
    if meeting.project_key not in ALLOWED_PROJECTS:
        raise HTTPException(status_code=400,
                            detail=f"Project {meeting.project_key} is not allowed")

    meeting_id = next(store.meeting_ids)
    record = meeting.model_dump(mode="json")
    record.update(id=meeting_id, status="processing", model=None, problems=[], error=None)
    store.meetings_db[meeting_id] = record

    try:
        plan = generate_mock_plan(meeting.transcript)
    except Exception:
        record["status"] = "failed"
        record["error"] = "AI processing failed"
        return {"meeting_id": meeting_id, "status": "failed",
                "message": "Processing failed. Nothing was written to Jira."}

    # AI output is untrusted: validate every action. A bad action never stops the others.
    for raw in plan["actions"]:
        try:
            action = Action(**raw)
        except ValidationError as e:
            reason = "; ".join(err["msg"] for err in e.errors())
            record["problems"].append({"action": raw, "reason": reason})
            continue

        reason = check_action(action, meeting.transcript)
        if reason:
            record["problems"].append({"action": raw, "reason": reason})
            continue

        action_id = next(store.action_ids)
        stored = action.model_dump()
        stored.update(id=action_id, meeting_id=meeting_id, state="pending")
        store.actions_db[action_id] = stored

    record["model"] = plan["model"]
    record["status"] = "ready"
    message = ("Meeting processed." if any(a["meeting_id"] == meeting_id
               for a in store.actions_db.values()) else "Nothing actionable was found in the notes.")
    return {"meeting_id": meeting_id, "status": "ready", "message": message}


@router.get("/meetings", response_model=List[MeetingHistoryItem])
def list_meetings():
    return list(store.meetings_db.values())


@router.get("/meetings/{meeting_id}", response_model=MeetingDetail)
def get_meeting(meeting_id: int):
    if meeting_id not in store.meetings_db:
        raise HTTPException(status_code=404, detail="Meeting not found")
    meeting = dict(store.meetings_db[meeting_id])
    meeting["actions"] = [a for a in store.actions_db.values() if a["meeting_id"] == meeting_id]
    return meeting
