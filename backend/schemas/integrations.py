from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class ProviderConnectionStatus(BaseModel):
    """Per-provider status for GET /integrations (frontend top-level keys)."""

    connected: bool
    connected_account: Optional[str] = None
    expires_at: Optional[str] = None
    needs_reauth: bool = False
    message: Optional[str] = None
    channels_count: Optional[int] = None


class ProjectTeamsChannel(BaseModel):
    project_key: str
    team_id: str
    channel_id: str
    team_name: Optional[str] = None
    channel_name: Optional[str] = None


class IntegrationsResponse(BaseModel):
    """Top-level provider keys + project defaults + Jira status."""

    wispr_flow: ProviderConnectionStatus
    microsoft_teams: ProviderConnectionStatus
    jira: Optional[ProviderConnectionStatus] = None
    project_teams_defaults: List[ProjectTeamsChannel] = []
    teams_channels_count: int = 0


class TeamsChannelCreateRequest(BaseModel):
    team_name: str = Field(..., min_length=1, max_length=120)
    channel_name: str = Field(..., min_length=1, max_length=120)
    webhook_url: str = Field(..., min_length=1)


class TeamsChannelItem(BaseModel):
    channel_id: str
    team_id: str
    team_name: str
    channel_name: str
    added_by: Optional[str] = None
    added_at: str = ""


class TeamsChannelDeleteResponse(BaseModel):
    deleted: bool
    channel_id: str
    message: str


class TeamSummary(BaseModel):
    id: str
    display_name: str


class ChannelSummary(BaseModel):
    id: str
    display_name: str
    team_id: Optional[str] = None
    team_name: Optional[str] = None
    added_at: Optional[str] = None


class ProjectTeamsChannelRequest(BaseModel):
    team_id: str = Field(..., min_length=1)
    channel_id: str = Field(..., min_length=1)
    team_name: Optional[str] = None
    channel_name: Optional[str] = None


class TeamsPostRequest(BaseModel):
    team_id: Optional[str] = None
    channel_id: str = Field(..., min_length=1)
    confirm_retry: bool = False


class TeamsPostResponse(BaseModel):
    id: Optional[str] = None
    meeting_id: str
    team_id: str
    channel_id: str
    message_id: Optional[str] = None
    web_url: Optional[str] = None
    posted_by: Optional[str] = None
    posted_at: str = ""
    status: Literal["sending", "sent", "unconfirmed", "failed"] = "sent"
    safe_error_code: Optional[str] = None
    already_posted: bool = False


class TeamsChannelTestResponse(BaseModel):
    """Result of POST /teams/channels/{channel_id}/test (PM-150). No post record is kept."""
    ok: bool
    channel_id: str
    status: Literal["sent"] = "sent"
    message_id: Optional[str] = None


class TeamsPreviewResponse(BaseModel):
    """Exact text of the card that POST /meetings/{id}/teams-post would send."""
    meeting_id: str
    text: str
    shortened: bool = False
