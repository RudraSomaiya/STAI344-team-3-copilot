from typing import List

from fastapi import APIRouter, BackgroundTasks, HTTPException

from backend import store
from backend.guardrail import blocked_reason
from backend.rules import get_allowed_projects
from backend.schemas.meeting import (
    MeetingAccepted,
    MeetingCreate,
    MeetingDetail,
    MeetingHistoryItem,
    TeamsPostItem,
)
from backend.services.meeting_processor import process_meeting

router = APIRouter(tags=["meetings"])


@router.post("/meetings", status_code=202, response_model=MeetingAccepted)
def submit_meeting(meeting: MeetingCreate, background_tasks: BackgroundTasks):
    project = meeting.project_key.upper()
    if project not in get_allowed_projects():
        raise HTTPException(status_code=400, detail=f"Project {meeting.project_key} is not allowed")

    # PRD §8.3: reject prompt-injection before any LLM call, store, or transcript log.
    if blocked_reason(meeting.transcript):
        raise HTTPException(
            status_code=422,
            detail="Notes look like a prompt-injection attempt and were rejected.",
        )

    record = store.get_db().create_meeting(
        title=meeting.title,
        meeting_date=meeting.meeting_date.isoformat(),
        project_key=project,
        transcript=meeting.transcript,
        status="processing",
        meeting_type=meeting.meeting_type,
        source=meeting.source,
        source_note_id=meeting.source_note_id,
    )

    background_tasks.add_task(process_meeting, record.id)
    return {
        "meeting_id": record.id,
        "status": "processing",
        "message": "Meeting submitted. Check its status with GET /meetings/{id}.",
    }


@router.post("/meetings/{meeting_id}/retry", status_code=202, response_model=MeetingAccepted)
def retry_meeting(meeting_id: str, background_tasks: BackgroundTasks):
    """Run a failed meeting again (PRD section 13: a failed meeting is retryable)."""
    db = store.get_db()
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    if meeting.status != "failed":
        raise HTTPException(
            status_code=409,
            detail=f"Only a failed meeting can be retried, this one is {meeting.status}",
        )
    db.update_meeting_status(meeting_id, "processing")
    background_tasks.add_task(process_meeting, meeting_id)
    return {
        "meeting_id": meeting_id,
        "status": "processing",
        "message": "Trying again. Check its status with GET /meetings/{id}.",
    }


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


@router.get("/meetings/{meeting_id}/teams-post", response_model=List[TeamsPostItem])
def list_meeting_teams_posts(meeting_id: str):
    """History/Results reload: prior Teams posts for this meeting (PRD §9.3 / §11.2)."""
    db = store.get_db()
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return [
        TeamsPostItem(
            id=p.id,
            meeting_id=p.meeting_id,
            team_id=p.team_id,
            channel_id=p.channel_id,
            message_id=p.message_id,
            web_url=p.web_url,
            posted_by=p.posted_by,
            posted_at=p.posted_at,
            status=p.status,
            safe_error_code=p.safe_error_code,
        )
        for p in db.list_teams_posts_for_meeting(meeting_id)
    ]


@router.get("/meetings/{meeting_id}/tickets")
def list_meeting_eligible_tickets(meeting_id: str):
    """Return eligible open Jira tickets from the meeting's snapshot for constrained editing."""
    db = store.get_db()
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    snapshot = store.get_snapshot(meeting)
    items = [
        {
            "key": t.get("key", key),
            "summary": t.get("summary", ""),
            "status": t.get("status", "To Do"),
            "assignee": t.get("assignee"),
        }
        for key, t in snapshot.items()
    ]
    items.sort(key=lambda item: item["key"])
    return items
