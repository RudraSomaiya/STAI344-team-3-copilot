import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.action import ActionResponse
from backend.schemas.result import ApplyResult

MeetingStatus = Literal["processing", "ready", "applied", "failed"]


class MeetingCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=200)
    meeting_date: datetime.date
    project_key: str = Field(min_length=1)
    transcript: str = Field(min_length=1, max_length=15000)


class MeetingAccepted(BaseModel):
    meeting_id: int
    status: MeetingStatus
    message: str


class MeetingHistoryItem(BaseModel):
    id: int
    title: str
    meeting_date: datetime.date
    status: MeetingStatus


class Problem(BaseModel):
    action: Dict[str, Any]
    reason: str


class MeetingDetail(BaseModel):
    id: int
    title: str
    meeting_date: datetime.date
    project_key: str
    status: MeetingStatus
    model: Optional[str] = None
    error: Optional[str] = None
    actions: List[ActionResponse] = []
    problems: List[Problem] = []
    results: List[ApplyResult] = []


class ApplyResponse(BaseModel):
    meeting_id: int
    status: MeetingStatus
    results: List[ApplyResult]
