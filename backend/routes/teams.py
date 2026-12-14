from typing import List

from fastapi import APIRouter, HTTPException

from backend import store
from backend.integrations.teams_client import TeamsClientError, TeamsGraphClient
from backend.rules import get_allowed_projects
from backend.schemas.integrations import (
    ChannelItem,
    ProjectTeamsChannel,
    TeamItem,
    TeamsChannelUpdate,
    TeamsConnectStartResponse,
    TeamsDisconnectStartResponse,
    TeamsPostRequest,
    TeamsPostResponse,
)
from backend.services.teams_gateway import (
    disconnect_teams,
    get_teams_client,
    issue_oauth_state,
    load_access_token,
    map_teams_error,
    require_teams_config,
)

router = APIRouter(tags=["teams"])


@router.post("/teams/connect", response_model=TeamsConnectStartResponse)
def teams_connect():
    """Wispr-style connect: returns authorization_url + CSRF state for the frontend."""
    client = get_teams_client()
    require_teams_config(client)
    state = issue_oauth_state()
    try:
        url = client.authorize_url(state=state)
    except TeamsClientError as exc:
        raise map_teams_error(exc)
    return TeamsConnectStartResponse(authorization_url=url, state=state)


@router.post("/teams/disconnect", response_model=TeamsDisconnectStartResponse)
def teams_disconnect():
    """Wispr-style disconnect: revoke stored Microsoft Teams credentials."""
    removed = disconnect_teams()
    message = (
        "Disconnected Microsoft Teams account."
        if removed
        else "Microsoft Teams was already disconnected."
    )
    # End state is always disconnected for the frontend.
    return TeamsDisconnectStartResponse(disconnected=True, message=message)


@router.get("/teams/teams", response_model=List[TeamItem])
def list_teams():
    client = get_teams_client()
    token = load_access_token(client)
    try:
        return [
            TeamItem(id=t["id"], display_name=t.get("display_name") or t.get("displayName") or "")
            for t in client.list_teams(token)
        ]
    except TeamsClientError as exc:
        raise map_teams_error(exc)


@router.get("/teams/{team_id}/channels", response_model=List[ChannelItem])
def list_channels(team_id: str):
    client = get_teams_client()
    token = load_access_token(client)
    try:
        return [
            ChannelItem(
                id=c["id"],
                display_name=c.get("display_name") or c.get("displayName") or "",
            )
            for c in client.list_channels(token, team_id)
        ]
    except TeamsClientError as exc:
        raise map_teams_error(exc)


@router.put("/projects/{project_key}/teams-channel", response_model=ProjectTeamsChannel)
def set_project_teams_channel(project_key: str, body: TeamsChannelUpdate):
    key = project_key.strip().upper()
    if key not in get_allowed_projects():
        raise HTTPException(400, detail=f"Project {project_key} is not allowed")
    record = store.get_db().set_project_teams_channel(
        key, body.team_id, body.channel_id, body.team_name, body.channel_name
    )
    return ProjectTeamsChannel(
        project_key=record.project_key,
        team_id=record.team_id,
        channel_id=record.channel_id,
        team_name=record.team_name,
        channel_name=record.channel_name,
    )


@router.post("/meetings/{meeting_id}/teams-post", response_model=TeamsPostResponse)
def post_meeting_to_teams(meeting_id: str, body: TeamsPostRequest):
    """Post meeting minutes to Teams. Independent of Jira apply. At-most-once per channel."""
    db = store.get_db()
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(404, detail="Meeting not found")
    if meeting.status == "processing":
        raise HTTPException(409, detail="Meeting is still processing")

    team_id = (body.team_id or "").strip()
    channel_id = (body.channel_id or "").strip()
    if not team_id or not channel_id:
        default = db.get_project_teams_channel(meeting.project_key)
        if default is None:
            raise HTTPException(400, detail={
                "code": "TEAMS_CHANNEL_REQUIRED",
                "message": (
                    "Provide team_id and channel_id, or save a default Teams channel "
                    "for the project."
                ),
            })
        team_id = team_id or default.team_id
        channel_id = channel_id or default.channel_id

    # Idempotent replay: any prior successful post for this meeting+channel.
    existing = db.get_teams_post(meeting_id, channel_id)
    if existing and not existing.safe_error_code and (existing.web_url or existing.message_id):
        return TeamsPostResponse(
            meeting_id=meeting_id,
            team_id=existing.team_id,
            channel_id=existing.channel_id,
            message_id=existing.message_id,
            web_url=existing.web_url,
            posted_by=existing.posted_by,
            posted_at=existing.posted_at,
            safe_error_code=existing.safe_error_code,
            replayed=True,
        )

    client = get_teams_client()
    token = load_access_token(client)
    # PRD §7.4 / §11.2: when summary omitted, post the transcript unchanged.
    summary = body.summary if body.summary is not None else meeting.transcript
    content = TeamsGraphClient.format_minutes(
        title=meeting.title,
        meeting_type=getattr(meeting, "meeting_type", None) or "standup",
        meeting_date=meeting.meeting_date,
        summary=summary,
    )
    try:
        posted = client.post_channel_message(token, team_id, channel_id, content)
    except TeamsClientError as exc:
        raise map_teams_error(exc)

    record = db.save_teams_post(
        meeting_id=meeting_id,
        team_id=team_id,
        channel_id=channel_id,
        message_id=posted.get("id"),
        web_url=posted.get("webUrl"),
        posted_by="signed-in-user",
    )
    return TeamsPostResponse(
        meeting_id=meeting_id,
        team_id=record.team_id,
        channel_id=record.channel_id,
        message_id=record.message_id,
        web_url=record.web_url,
        posted_by=record.posted_by,
        posted_at=record.posted_at,
        safe_error_code=record.safe_error_code,
        replayed=False,
    )
