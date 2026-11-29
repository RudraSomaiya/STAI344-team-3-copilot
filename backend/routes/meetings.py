from typing import List

from fastapi import APIRouter, BackgroundTasks, HTTPException

from backend import store
from backend.rules import get_allowed_projects
from backend.schemas.meeting import (MeetingAccepted, MeetingCreate, MeetingDetail,
                                     MeetingHistoryItem)
from backend.services.meeting_processor import process_meeting

router = APIRouter(tags=["meetings"])


@router.post("/meetings", status_code=202, response_model=MeetingAccepted)
def submit_meeting(meeting: MeetingCreate, background_tasks: BackgroundTasks):
    if meeting.project_key not in get_allowed_projects():
        raise HTTPException(status_code=400,
                            detail=f"Project {meeting.project_key} is not allowed")

    meeting_id = next(store.meeting_ids)
    record = meeting.model_dump(mode="json")
    record.update(id=meeting_id, status="processing", model=None,
                  problems=[], error=None, tickets={})
    store.meetings_db[meeting_id] = record

    # The AI can take seconds, so answer now and process in the background.
    background_tasks.add_task(process_meeting, meeting_id)
    return {"meeting_id": meeting_id, "status": "processing",
            "message": "Meeting submitted. Check its status with GET /meetings/{id}."}


@router.get("/meetings", response_model=List[MeetingHistoryItem])
def list_meetings():
    return list(store.meetings_db.values())


@router.get("/meetings/{meeting_id}", response_model=MeetingDetail)
def get_meeting(meeting_id: int):
    if meeting_id not in store.meetings_db:
        raise HTTPException(status_code=404, detail="Meeting not found")
    meeting = dict(store.meetings_db[meeting_id])
    actions = [a for a in store.actions_db.values() if a["meeting_id"] == meeting_id]
    meeting["actions"] = actions
    meeting["results"] = [store.results_db[a["id"]] for a in actions if a["id"] in store.results_db]
    return meeting
