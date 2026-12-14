"""Teams Graph client helpers for routes (Arya A3/A4).

Uses Dakshya's integrations store: service key is ``microsoft`` (PRD v1.1 / PM-135).
"""
from __future__ import annotations

import os
import secrets
import time
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

from fastapi import HTTPException

from backend import store
from backend.integrations.teams_client import (
    TeamsClientError,
    TeamsConfig,
    TeamsGraphClient,
    TokenBundle,
)

TEAMS_SERVICE = "microsoft"

_client: Optional[TeamsGraphClient] = None
# CSRF state -> expiry epoch seconds (short-lived, in-memory).
_oauth_states: Dict[str, float] = {}
_STATE_TTL_SECONDS = 600


def get_teams_client() -> TeamsGraphClient:
    global _client
    if _client is None:
        _client = TeamsGraphClient(TeamsConfig.from_env())
    return _client


def set_teams_client(client: Optional[TeamsGraphClient]) -> None:
    """Tests inject a mock client here."""
    global _client
    _client = client


def clear_oauth_states() -> None:
    _oauth_states.clear()


def require_teams_config(client: TeamsGraphClient) -> None:
    if not client.config.configured():
        raise HTTPException(503, detail={
            "code": "TEAMS_NOT_CONFIGURED",
            "message": "Microsoft Teams is not configured. Set MS_CLIENT_ID in .env.",
        })


def issue_oauth_state() -> str:
    _prune_states()
    state = secrets.token_urlsafe(32)
    _oauth_states[state] = time.time() + _STATE_TTL_SECONDS
    return state


def consume_oauth_state(state: str) -> None:
    _prune_states()
    expires = _oauth_states.pop((state or "").strip(), None)
    if expires is None:
        raise HTTPException(400, detail={
            "code": "TEAMS_AUTH_FAILED",
            "message": "Invalid or expired OAuth state.",
        })


def _prune_states() -> None:
    now = time.time()
    expired = [k for k, exp in _oauth_states.items() if exp <= now]
    for key in expired:
        _oauth_states.pop(key, None)


def _token_expired(expires_at: Optional[str]) -> bool:
    if not expires_at:
        return False
    try:
        raw = expires_at.replace("Z", "+00:00")
        when = datetime.fromisoformat(raw)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return when <= datetime.now(timezone.utc)
    except ValueError:
        return False


def load_access_token(client: TeamsGraphClient) -> str:
    db = store.get_db()
    tokens = db.get_integration_tokens(TEAMS_SERVICE)
    rec = db.get_integration(TEAMS_SERVICE)
    if not tokens or not tokens.get("access_token"):
        raise HTTPException(401, detail={
            "code": "TEAMS_NOT_CONNECTED",
            "message": "Connect Microsoft Teams before using this endpoint.",
        })

    access = str(tokens["access_token"])
    refresh = tokens.get("refresh_token")
    # expires_at may live in the token blob and/or the integrations row.
    expires_at = tokens.get("expires_at") or (rec.expires_at if rec else None)
    if refresh and _token_expired(str(expires_at) if expires_at else None):
        try:
            bundle = client.refresh(str(refresh))
        except TeamsClientError as exc:
            raise map_teams_error(exc)
        if not bundle.account_label and rec:
            bundle.account_label = rec.connected_account
        # Keep connected_account current after refresh when Graph /me is available.
        if bundle.access_token and not bundle.account_label:
            try:
                bundle.account_label = client.fetch_account_label(bundle.access_token)
            except TeamsClientError:
                pass
        save_token_bundle(bundle)
        access = bundle.access_token
    return access


def save_token_bundle(bundle: TokenBundle) -> None:
    tokens = {"access_token": bundle.access_token}
    if bundle.refresh_token:
        tokens["refresh_token"] = bundle.refresh_token
    if bundle.expires_at:
        tokens["expires_at"] = bundle.expires_at
    store.get_db().save_integration_connection(
        TEAMS_SERVICE,
        connected_account=bundle.account_label,
        tokens=tokens,
        expires_at=bundle.expires_at,
    )


def disconnect_teams() -> bool:
    return store.get_db().disconnect_integration(TEAMS_SERVICE)


def map_teams_error(exc: TeamsClientError) -> HTTPException:
    status = exc.status_code or 502
    if exc.safe_code == "TEAMS_TIMEOUT":
        status = 504
    elif status == 401:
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
