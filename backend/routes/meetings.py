from typing import List

from fastapi import APIRouter, BackgroundTasks, HTTPException

from backend import store
from backend.guardrail import blocked_reason
from backend.rules import get_allowed_projects
from backend.schemas.meeting import (MeetingAccepted, MeetingCreate, MeetingDetail,
                                     MeetingHistoryItem)
from backend.services.meeting_processor import process_meeting

router = APIRouter(tags=["meetings"])


@router.post("/meetings", status_code=202, response_model=MeetingAccepted)
def submit_meeting(meeting: MeetingCreate, background_tasks: BackgroundTasks):
    project = meeting.project_key.upper()
    if project not in get_allowed_projects():
        raise HTTPException(status_code=400, detail=f"Project {meeting.project_key} is not allowed")

    # PRD §8.3: reject prompt-injection before any LLM call, store, or transcript log.
    if blocked_reason(meeting.transcript):
        raise HTTPException(status_code=422, detail="Notes look like a prompt-injection attempt and were rejected.")

    record = store.get_db().create_meeting(
        title=meeting.title, meeting_date=meeting.meeting_date.isoformat(),
        project_key=project, transcript=meeting.transcript, status="processing",
        meeting_type=meeting.meeting_type, source=meeting.source,
        source_note_id=meeting.source_note_id)

    # The AI can take seconds, so answer now and process in the background.
    background_tasks.add_task(process_meeting, record.id)
    return {"meeting_id": record.id, "status": "processing",
            "message": "Meeting submitted. Check its status with GET /meetings/{id}."}


@router.post("/meetings/{meeting_id}/retry", status_code=202, response_model=MeetingAccepted)
def retry_meeting(meeting_id: str, background_tasks: BackgroundTasks):
    """Run a failed meeting again (PRD section 13: a failed meeting is retryable)."""
    db = store.get_db()
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    if meeting.status != "failed":
        raise HTTPException(status_code=409, detail=f"Only a failed meeting can be retried, this one is {meeting.status}")
    db.update_meeting_status(meeting_id, "processing")
    background_tasks.add_task(process_meeting, meeting_id)
    return {"meeting_id": meeting_id, "status": "processing",
            "message": "Trying again. Check its status with GET /meetings/{id}."}


@router.get("/meetings", response_model=List[MeetingHistoryItem])
def list_meetings():
    return [m.to_dict() for m in store.get_db().list_meetings()]


@router.get("/meetings/{meeting_id}", response_model=MeetingDetail)
def get_meeting(meeting_id: str):
    db = store.get_db()
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return store.meeting_detail(db, meeting)
