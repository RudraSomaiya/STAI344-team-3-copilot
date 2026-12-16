from datetime import datetime, timezone
import os

from fastapi import APIRouter

from backend import store
from backend.schemas.integrations import (
    IntegrationsResponse,
    ProjectTeamsChannel,
    ProviderConnectionStatus,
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


def _wispr_status() -> ProviderConnectionStatus:
    db = store.get_db()
    rec = db.get_integration("wispr_flow")
    tokens = db.get_integration_tokens("wispr_flow") or {}
    has_access = bool(tokens.get("access_token"))
    if rec is None or not has_access:
        return ProviderConnectionStatus(
            connected=False,
            connected_account=rec.connected_account if rec else None,
            expires_at=rec.expires_at if rec else None,
            needs_reauth=False,
            message="Wispr Flow is not connected.",
        )

    has_refresh = bool(tokens.get("refresh_token"))
    if _is_expired(rec.expires_at) and not has_refresh:
        return ProviderConnectionStatus(
            connected=False,
            connected_account=rec.connected_account,
            expires_at=rec.expires_at,
            needs_reauth=True,
            message="Wispr Flow sign-in expired. Please reconnect.",
        )

    return ProviderConnectionStatus(
        connected=True,
        connected_account=rec.connected_account,
        expires_at=rec.expires_at,
        needs_reauth=False,
        message="Connected to Wispr Flow.",
    )


def _teams_webhook_status() -> tuple[ProviderConnectionStatus, int]:
    db = store.get_db()
    channels = db.list_teams_channels()
    count = len(channels)
    if count == 0:
        return (
            ProviderConnectionStatus(
                connected=False,
                connected_account=None,
                needs_reauth=False,
                channels_count=0,
                message="No Teams webhook channels saved. Add one in Settings.",
            ),
            0,
        )
    label = f"{count} channel saved" if count == 1 else f"{count} channels saved"
    return (
        ProviderConnectionStatus(
            connected=True,
            connected_account=label,
            needs_reauth=False,
            channels_count=count,
            message=f"Microsoft Teams Workflows ({label}).",
        ),
        count,
    )


def _jira_status() -> ProviderConnectionStatus:
    mode = (os.getenv("JIRA_MODE") or "mock").strip().lower()
    if mode != "real":
        return ProviderConnectionStatus(
            connected=True,
            connected_account="mock",
            message="Jira mock mode active.",
        )
    has_creds = bool(
        (os.getenv("JIRA_URL") or "").strip()
        and (os.getenv("JIRA_USERNAME") or "").strip()
        and (os.getenv("JIRA_API_TOKEN") or "").strip()
    )
    return ProviderConnectionStatus(
        connected=has_creds,
        connected_account="real" if has_creds else None,
        message="Jira configured (real mode)." if has_creds else "Jira credentials not configured.",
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
    teams_status, count = _teams_webhook_status()
    return IntegrationsResponse(
        wispr_flow=_wispr_status(),
        microsoft_teams=teams_status,
        jira=_jira_status(),
        project_teams_defaults=defaults,
        teams_channels_count=count,
    )
