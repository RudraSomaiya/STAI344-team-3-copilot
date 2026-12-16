"""Teams Workflows Webhook & Minutes Posting Routes (PRD v1.2 §9.3, §9.5, §11.2)."""

from typing import List

from fastapi import APIRouter, HTTPException

from backend import store
from backend.integrations.teams_client import TeamsClientError, validate_webhook_url
from backend.rules import get_allowed_projects
from backend.schemas.integrations import (
    ChannelSummary,
    ProjectTeamsChannel,
    ProjectTeamsChannelRequest,
    TeamsChannelCreateRequest,
    TeamsChannelDeleteResponse,
    TeamsChannelItem,
    TeamsPostRequest,
    TeamsPostResponse,
    TeamSummary,
)
from backend.services.teams_gateway import (
    get_teams_client,
    list_saved_channels,
    list_saved_teams,
    map_teams_error,
)

router = APIRouter(tags=["teams"])


@router.post("/teams/channels", response_model=TeamsChannelItem, status_code=201)
def add_teams_channel(body: TeamsChannelCreateRequest):
    """Validate and save a Teams Workflows webhook channel (URL encrypted at rest)."""
    try:
        validated_url = validate_webhook_url(body.webhook_url)
    except TeamsClientError as exc:
        raise map_teams_error(exc)

    db = store.get_db()
    rec = db.add_teams_channel(
        team_name=body.team_name,
        channel_name=body.channel_name,
        webhook_url=validated_url,
        added_by="settings",
    )
    return TeamsChannelItem(**rec.to_public_dict())


@router.get("/teams/channels", response_model=List[TeamsChannelItem])
def list_all_teams_channels():
    """List all saved Teams Workflows webhook channels (without webhook URLs)."""
    db = store.get_db()
    return [TeamsChannelItem(**rec.to_public_dict()) for rec in db.list_teams_channels()]


@router.delete("/teams/channels/{channel_id}", response_model=TeamsChannelDeleteResponse)
def delete_teams_channel(channel_id: str):
    """Remove a saved Teams webhook channel. Past teams_posts history is preserved."""
    db = store.get_db()
    deleted = db.delete_teams_channel(channel_id)
    if not deleted:
        raise HTTPException(
            404,
            detail={
                "code": "TEAMS_CHANNEL_NOT_FOUND",
                "message": "Teams channel not found.",
            },
        )
    return TeamsChannelDeleteResponse(
        deleted=True,
        channel_id=channel_id,
        message="Teams channel removed.",
    )


@router.get("/teams/teams", response_model=List[TeamSummary])
def list_teams():
    """List teams that have at least one saved Teams Workflows webhook channel."""
    return [TeamSummary(**item) for item in list_saved_teams()]


@router.get("/teams/{team_id}/channels", response_model=List[ChannelSummary])
def list_channels(team_id: str):
    """List saved channels for the selected team."""
    return [ChannelSummary(**item) for item in list_saved_channels(team_id)]


@router.put("/projects/{project_key}/teams-channel", response_model=ProjectTeamsChannel)
def set_project_teams_channel(project_key: str, body: ProjectTeamsChannelRequest):
    """Save the default Teams channel for an allowlisted Jira project."""
    clean_key = project_key.strip().upper()
    if clean_key not in get_allowed_projects():
        raise HTTPException(
            404,
            detail={
                "code": "PROJECT_NOT_FOUND",
                "message": f"Project '{clean_key}' is not in the allowlist.",
            },
        )

    db = store.get_db()
    channel_rec = db.get_teams_channel(body.channel_id)
    if channel_rec is None:
        raise HTTPException(
            404,
            detail={
                "code": "TEAMS_CHANNEL_NOT_FOUND",
                "message": "Selected Teams channel does not exist or was deleted.",
            },
        )

    saved = db.set_project_teams_channel(
        clean_key,
        team_id=channel_rec.team_id,
        channel_id=channel_rec.channel_id,
        team_name=body.team_name or channel_rec.team_name,
        channel_name=body.channel_name or channel_rec.channel_name,
    )
    return ProjectTeamsChannel(
        project_key=saved.project_key,
        team_id=saved.team_id,
        channel_id=saved.channel_id,
        team_name=saved.team_name,
        channel_name=saved.channel_name,
    )


@router.post("/meetings/{meeting_id}/teams-post", response_model=TeamsPostResponse)
def post_meeting_to_teams(meeting_id: str, body: TeamsPostRequest):
    """Explicitly post meeting minutes to a saved Microsoft Teams Workflows webhook channel."""
    db = store.get_db()
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(
            404,
            detail={"code": "MEETING_NOT_FOUND", "message": "Meeting not found"},
        )

    channel_rec = db.get_teams_channel(body.channel_id)
    if channel_rec is None:
        raise HTTPException(
            404,
            detail={
                "code": "TEAMS_CHANNEL_NOT_FOUND",
                "message": "Selected Teams channel no longer exists. Please select another channel.",
            },
        )

    existing = db.get_teams_post(meeting_id, body.channel_id)
    if existing is not None:
        if existing.status == "sent":
            return TeamsPostResponse(
                id=existing.id,
                meeting_id=existing.meeting_id,
                team_id=existing.team_id,
                channel_id=existing.channel_id,
                message_id=existing.message_id,
                web_url=existing.web_url,
                posted_by=existing.posted_by,
                posted_at=existing.posted_at,
                status="sent",
                safe_error_code=existing.safe_error_code,
                already_posted=True,
            )
        if existing.status == "sending":
            raise HTTPException(
                409,
                detail={
                    "code": "TEAMS_POST_IN_PROGRESS",
                    "message": "A Teams post for this meeting and channel is already in progress.",
                },
            )
        if existing.status == "unconfirmed" and not body.confirm_retry:
            raise HTTPException(
                409,
                detail={
                    "code": "TEAMS_POST_UNCONFIRMED",
                    "message": "A previous Teams post timed out and may have been delivered. Check the channel and confirm before retrying.",
                },
            )

    webhook_url = db.get_teams_channel_webhook_url(body.channel_id)
    if not webhook_url:
        raise HTTPException(
            404,
            detail={
                "code": "TEAMS_CHANNEL_NOT_FOUND",
                "message": "Webhook configuration for this channel is missing.",
            },
        )

    team_id = body.team_id or channel_rec.team_id
    db.save_teams_post(
        meeting_id=meeting_id,
        team_id=team_id,
        channel_id=channel_rec.channel_id,
        posted_by="webhook",
        status="sending",
    )

    client = get_teams_client()
    card = client.format_adaptive_card(
        title=meeting.title,
        meeting_type=meeting.meeting_type,
        meeting_date=meeting.meeting_date,
        project_key=meeting.project_key,
        summary=meeting.transcript,
    )

    try:
        posted = client.post_webhook_card(webhook_url, card)
    except TeamsClientError as exc:
        post_status = "unconfirmed" if exc.code == "TEAMS_TIMEOUT" else "failed"
        db.save_teams_post(
            meeting_id=meeting_id,
            team_id=team_id,
            channel_id=channel_rec.channel_id,
            posted_by="webhook",
            status=post_status,
            safe_error_code=exc.code,
            details=exc.message,
        )
        raise map_teams_error(exc)

    rec = db.save_teams_post(
        meeting_id=meeting_id,
        team_id=team_id,
        channel_id=channel_rec.channel_id,
        message_id=posted.get("message_id"),
        web_url=posted.get("web_url"),
        posted_by="webhook",
        status="sent",
        safe_error_code=None,
        details={"team_name": channel_rec.team_name, "channel_name": channel_rec.channel_name},
    )
    return TeamsPostResponse(
        id=rec.id,
        meeting_id=rec.meeting_id,
        team_id=rec.team_id,
        channel_id=rec.channel_id,
        message_id=rec.message_id,
        web_url=rec.web_url,
        posted_by=rec.posted_by,
        posted_at=rec.posted_at,
        status="sent",
        safe_error_code=rec.safe_error_code,
        already_posted=False,
    )
