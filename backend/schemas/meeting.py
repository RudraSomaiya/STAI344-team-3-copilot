import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.action import ActionResponse
from backend.schemas.apply import ActionResultItem

MeetingStatus = Literal["processing", "ready", "applied", "failed"]


class MeetingCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=200)
    meeting_date: datetime.date
    project_key: str = Field(min_length=1)
    transcript: str = Field(min_length=1, max_length=15000)


class MeetingAccepted(BaseModel):
    meeting_id: str
    status: MeetingStatus
    message: str


class MeetingHistoryItem(BaseModel):
    id: str
    title: str
    meeting_date: datetime.date
    status: MeetingStatus


class Problem(BaseModel):
    action: Dict[str, Any]
    reason: str


class MeetingDetail(BaseModel):
    id: str
    title: str
    meeting_date: datetime.date
    project_key: str
    status: MeetingStatus
    model: Optional[str] = None
    error: Optional[str] = None
    message: Optional[str] = None
    actions: List[ActionResponse] = []
    problems: List[Problem] = []
    results: List[ActionResultItem] = []
