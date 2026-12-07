"""Builds / refreshes the Teams Graph client for routes (Arya A3/A4)."""
from __future__ import annotations

import os
from typing import Optional

from fastapi import HTTPException

from backend import store
from backend.integrations.teams_client import TeamsClientError, TeamsConfig, TeamsGraphClient, TokenBundle

_client: Optional[TeamsGraphClient] = None


def get_teams_client() -> TeamsGraphClient:
    global _client
    if _client is None:
        _client = TeamsGraphClient(TeamsConfig.from_env())
    return _client


def set_teams_client(client: Optional[TeamsGraphClient]) -> None:
    """Tests inject a mock client here."""
    global _client
    _client = client


def require_teams_config(client: TeamsGraphClient) -> None:
    if not client.config.configured():
        raise HTTPException(503, detail={
            "code": "TEAMS_NOT_CONFIGURED",
            "message": "Microsoft Teams is not configured. Set MS_CLIENT_ID in .env.",
        })


def load_access_token(client: TeamsGraphClient) -> str:
    db = store.get_db()
    tokens = db.get_integration_tokens("teams")
    if not tokens or not tokens.get("access_token"):
        raise HTTPException(401, detail={
            "code": "TEAMS_NOT_CONNECTED",
            "message": "Connect Microsoft Teams before using this endpoint.",
        })
    return str(tokens["access_token"])


def save_token_bundle(bundle: TokenBundle) -> None:
    store.get_db().save_integration_tokens(
        "teams",
        access_token=bundle.access_token,
        refresh_token=bundle.refresh_token,
        expires_at=bundle.expires_at,
        account_label=bundle.account_label,
    )


def map_teams_error(exc: TeamsClientError) -> HTTPException:
    status = exc.status_code or 502
    if status == 401:
        status = 401
    elif status == 403:
        status = 403
    elif status == 404:
        status = 404
    elif status < 400:
        status = 502
    return HTTPException(status, detail={"code": exc.safe_code, "message": str(exc)})


def teams_configured_in_env() -> bool:
    return bool((os.getenv("MS_CLIENT_ID") or "").strip())
