import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.action import ActionResponse
from backend.schemas.apply import ActionResultItem

MeetingStatus = Literal["processing", "ready", "applied", "failed"]
MeetingType = Literal["standup", "sprint_planning", "sprint_review", "retrospective", "other"]
MeetingSource = Literal["manual", "wispr_flow"]


class MeetingCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=200)
    meeting_date: datetime.date
    project_key: str = Field(min_length=1)
    transcript: str = Field(min_length=1, max_length=15000)
    meeting_type: MeetingType = "standup"
    source: MeetingSource = "manual"
    source_note_id: Optional[str] = None


class MeetingAccepted(BaseModel):
    meeting_id: str
    status: MeetingStatus
    message: str


class MeetingHistoryItem(BaseModel):
    id: str
    title: str
    meeting_date: datetime.date
    project_key: str
    status: MeetingStatus
    meeting_type: MeetingType = "standup"
    source: MeetingSource = "manual"
    source_note_id: Optional[str] = None


class Problem(BaseModel):
    action: Dict[str, Any]
    reason: str


class TeamsPostItem(BaseModel):
    id: Optional[str] = None
    meeting_id: str
    team_id: str
    channel_id: str
    message_id: Optional[str] = None
    web_url: Optional[str] = None
    posted_by: Optional[str] = None
    posted_at: str = ""
    status: str = "sent"
    safe_error_code: Optional[str] = None


class MeetingDetail(BaseModel):
    id: str
    title: str
    meeting_date: datetime.date
    project_key: str
    status: MeetingStatus
    meeting_type: MeetingType = "standup"
    source: MeetingSource = "manual"
    source_note_id: Optional[str] = None
    # Needed for Results -> Post minutes preview (frontend).
    transcript: Optional[str] = None
    model: Optional[str] = None
    error: Optional[str] = None
    message: Optional[str] = None
    actions: List[ActionResponse] = []
    problems: List[Problem] = []
    results: List[ActionResultItem] = []
    teams_posts: List[TeamsPostItem] = []
    teams_post: Optional[TeamsPostItem] = None

