from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class IntegrationStatus(BaseModel):
    # Matches Dakshya's integrations.service values on main (PM-135).
    provider: Literal["microsoft", "wispr_flow"]
    connected: bool
    connected_account: Optional[str] = None


class ProjectTeamsChannel(BaseModel):
    project_key: str
    team_id: str
    channel_id: str
    team_name: Optional[str] = None
    channel_name: Optional[str] = None


class IntegrationsResponse(BaseModel):
    integrations: List[IntegrationStatus]
    project_channels: List[ProjectTeamsChannel] = []


class TeamsConnectResponse(BaseModel):
    authorize_url: str


class TeamsDisconnectResponse(BaseModel):
    message: str
    connected: bool = False


class TeamItem(BaseModel):
    id: str
    displayName: str


class ChannelItem(BaseModel):
    id: str
    displayName: str


class TeamsChannelUpdate(BaseModel):
    team_id: str = Field(min_length=1)
    channel_id: str = Field(min_length=1)
    team_name: Optional[str] = None
    channel_name: Optional[str] = None


class TeamsPostRequest(BaseModel):
    team_id: Optional[str] = None
    channel_id: Optional[str] = None
    # When omitted, POST uses the meeting transcript unchanged (PRD §7.4 / §11.2).
    summary: Optional[str] = None


class TeamsPostResponse(BaseModel):
    meeting_id: str
    team_id: str
    channel_id: str
    message_id: Optional[str] = None
    web_url: Optional[str] = None
    replayed: bool = False
