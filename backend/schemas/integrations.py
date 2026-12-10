from typing import List, Optional
from pydantic import BaseModel, Field


class ProviderConnectionStatus(BaseModel):
    """Per-provider status for GET /integrations (frontend top-level keys)."""

    connected: bool
    connected_account: Optional[str] = None
    expires_at: Optional[str] = None
    needs_reauth: bool = False
    message: Optional[str] = None


class ProjectTeamsChannel(BaseModel):
    project_key: str
    team_id: str
    channel_id: str
    team_name: Optional[str] = None
    channel_name: Optional[str] = None


class IntegrationsResponse(BaseModel):
    """Nishi's expected shape: top-level provider keys + project defaults."""

    wispr_flow: ProviderConnectionStatus
    microsoft_teams: ProviderConnectionStatus
    project_teams_defaults: List[ProjectTeamsChannel] = []


class TeamsConnectResponse(BaseModel):
    """Legacy integrations-route response (authorize_url only)."""

    authorize_url: str


class TeamsConnectStartResponse(BaseModel):
    """Wispr-style connect payload for POST /teams/connect."""

    authorization_url: str
    state: str


class TeamsDisconnectResponse(BaseModel):
    """Legacy DELETE /integrations/teams response."""

    message: str
    connected: bool = False


class TeamsDisconnectStartResponse(BaseModel):
    """Wispr-style disconnect payload for POST /teams/disconnect."""

    disconnected: bool
    message: str


class TeamItem(BaseModel):
    id: str
    display_name: str


class ChannelItem(BaseModel):
    id: str
    display_name: str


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
    posted_by: Optional[str] = None
    posted_at: Optional[str] = None
    safe_error_code: Optional[str] = None
    replayed: bool = False
