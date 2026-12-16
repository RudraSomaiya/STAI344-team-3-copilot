"""Teams Workflows Webhook Gateway & Seeding (PRD v1.2 §9.3, §9.5, §11.2).

Manages:
- TeamsClient instantiation
- Startup seeding from TEAMS_WEBHOOK_URL, TEAMS_TEAM_NAME, TEAMS_CHANNEL_NAME
- Listing saved teams and channels from SQLite
- Error mapping to FastAPI HTTPException with safe error codes
"""

from __future__ import annotations

import logging
import os
from typing import Dict, List, Optional

from fastapi import HTTPException

from backend import store
from backend.db.repository import DarnDatabase
from backend.integrations.teams_client import (
    TeamsClient,
    TeamsClientError,
    validate_webhook_url,
)

logger = logging.getLogger(__name__)


def get_teams_client() -> TeamsClient:
    return TeamsClient()


def map_teams_error(exc: TeamsClientError) -> HTTPException:
    return HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.code, "message": exc.message, "details": exc.details},
    )


def seed_teams_webhook_from_env(db: Optional[DarnDatabase] = None) -> None:
    """Seed a default Teams Workflows webhook channel from .env on startup if configured."""
    raw_url = (os.getenv("TEAMS_WEBHOOK_URL") or "").strip()
    if not raw_url:
        return

    team_name = (os.getenv("TEAMS_TEAM_NAME") or "DARN").strip() or "DARN"
    channel_name = (os.getenv("TEAMS_CHANNEL_NAME") or "Minutes of Meetings").strip() or "Minutes of Meetings"

    try:
        validated_url = validate_webhook_url(raw_url)
    except TeamsClientError as exc:
        logger.warning("Skipping invalid TEAMS_WEBHOOK_URL from environment: %s", exc.message)
        return

    repo = db or store.get_db()
    existing = repo.list_teams_channels()
    for ch in existing:
        if (
            ch.team_name.strip().lower() == team_name.lower()
            and ch.channel_name.strip().lower() == channel_name.lower()
        ):
            return

    repo.add_teams_channel(
        team_name=team_name,
        channel_name=channel_name,
        webhook_url=validated_url,
        added_by="env_seed",
    )


def list_saved_teams(db: Optional[DarnDatabase] = None) -> List[Dict[str, str]]:
    """Return distinct teams from saved Teams webhook channels."""
    repo = db or store.get_db()
    channels = repo.list_teams_channels()
    seen: Dict[str, Dict[str, str]] = {}
    for ch in channels:
        if ch.team_id not in seen:
            seen[ch.team_id] = {
                "id": ch.team_id,
                "display_name": ch.team_name,
            }
    return list(seen.values())


def list_saved_channels(team_id: str, db: Optional[DarnDatabase] = None) -> List[Dict[str, Optional[str]]]:
    """Return saved channels belonging to a given team_id."""
    repo = db or store.get_db()
    channels = repo.list_teams_channels(team_id=team_id)
    return [
        {
            "id": ch.channel_id,
            "team_id": ch.team_id,
            "team_name": ch.team_name,
            "display_name": ch.channel_name,
            "added_at": ch.added_at,
        }
        for ch in channels
    ]
