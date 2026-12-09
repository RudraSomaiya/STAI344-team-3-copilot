from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse

from backend import store
from backend.integrations.teams_client import TeamsClientError
from backend.schemas.integrations import (
    IntegrationStatus,
    IntegrationsResponse,
    ProjectTeamsChannel,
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


@router.get("/integrations", response_model=IntegrationsResponse)
def get_integrations():
    db = store.get_db()
    teams = db.get_integration(TEAMS_SERVICE)
    wispr = db.get_integration("wispr_flow")
    channels = [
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
        integrations=[
            IntegrationStatus(
                provider="microsoft",
                connected=bool(teams and teams.is_connected),
                connected_account=teams.connected_account if teams else None,
            ),
            IntegrationStatus(
                provider="wispr_flow",
                connected=bool(wispr and wispr.is_connected),
                connected_account=wispr.connected_account if wispr else None,
            ),
        ],
        project_channels=channels,
    )


@router.get("/integrations/teams/connect", response_model=TeamsConnectResponse)
def teams_connect():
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
def teams_disconnect():
    disconnect_teams()
    return TeamsDisconnectResponse(message="Microsoft Teams disconnected", connected=False)
