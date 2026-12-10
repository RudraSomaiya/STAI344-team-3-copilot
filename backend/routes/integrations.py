from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse

from backend import store
from backend.integrations.teams_client import TeamsClientError
from backend.schemas.integrations import (
    IntegrationsResponse,
    ProjectTeamsChannel,
    ProviderConnectionStatus,
    TeamsConnectResponse,
    TeamsDisconnectResponse,
)
from backend.services.teams_gateway import (
    TEAMS_SERVICE,
    consume_oauth_state,
    disconnect_teams,
    get_teams_client,
    issue_oauth_state,
    map_teams_error,
    require_teams_config,
    save_token_bundle,
)

router = APIRouter(tags=["integrations"])


def _is_expired(expires_at: str | None) -> bool:
    if not expires_at:
        return False
    try:
        when = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return when <= datetime.now(timezone.utc)
    except ValueError:
        return False


def _provider_status(service: str, label: str) -> ProviderConnectionStatus:
    db = store.get_db()
    rec = db.get_integration(service)
    tokens = db.get_integration_tokens(service) or {}
    has_access = bool(tokens.get("access_token"))
    if rec is None or not has_access:
        return ProviderConnectionStatus(
            connected=False,
            connected_account=rec.connected_account if rec else None,
            expires_at=rec.expires_at if rec else None,
            needs_reauth=False,
            message=f"{label} is not connected.",
        )

    has_refresh = bool(tokens.get("refresh_token"))
    if _is_expired(rec.expires_at) and not has_refresh:
        return ProviderConnectionStatus(
            connected=False,
            connected_account=rec.connected_account,
            expires_at=rec.expires_at,
            needs_reauth=True,
            message=f"{label} sign-in expired. Please reconnect.",
        )

    return ProviderConnectionStatus(
        connected=True,
        connected_account=rec.connected_account,
        expires_at=rec.expires_at,
        needs_reauth=False,
        message=f"Connected to {label}.",
    )


@router.get("/integrations", response_model=IntegrationsResponse)
def get_integrations():
    db = store.get_db()
    defaults = [
        ProjectTeamsChannel(
            project_key=c.project_key,
            team_id=c.team_id,
            channel_id=c.channel_id,
            team_name=c.team_name,
            channel_name=c.channel_name,
        )
        for c in db.list_project_teams_channels()
    ]
    return IntegrationsResponse(
        wispr_flow=_provider_status("wispr_flow", "Wispr Flow"),
        microsoft_teams=_provider_status(TEAMS_SERVICE, "Microsoft Teams"),
        project_teams_defaults=defaults,
    )


@router.get("/integrations/teams/connect", response_model=TeamsConnectResponse)
def teams_connect_legacy():
    """Legacy connect route kept for compatibility; prefer POST /teams/connect."""
    client = get_teams_client()
    require_teams_config(client)
    state = issue_oauth_state()
    try:
        return TeamsConnectResponse(authorize_url=client.authorize_url(state=state))
    except TeamsClientError as exc:
        raise map_teams_error(exc)


@router.get("/integrations/teams/callback")
def teams_callback(code: str = Query(...), state: str = Query(...)):
    consume_oauth_state(state)
    client = get_teams_client()
    require_teams_config(client)
    try:
        bundle = client.exchange_code(code)
    except TeamsClientError as exc:
        raise map_teams_error(exc)
    if not bundle.access_token:
        raise HTTPException(
            502,
            detail={"code": "TEAMS_AUTH_FAILED", "message": "No access token returned"},
        )
    save_token_bundle(bundle)
    frontend = "http://localhost:5173"
    return RedirectResponse(url=f"{frontend}/?teams=connected")


@router.delete("/integrations/teams", response_model=TeamsDisconnectResponse)
def teams_disconnect_legacy():
    """Legacy disconnect route kept for compatibility; prefer POST /teams/disconnect."""
    disconnect_teams()
    return TeamsDisconnectResponse(message="Microsoft Teams disconnected", connected=False)
