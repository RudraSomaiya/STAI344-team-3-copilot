"""Builds the JiraIssueService the apply endpoint uses.

Writes happen only when JIRA_MODE=real and the Jira settings in .env are complete.
Uses the shared long-lived Jira MCP session pool (PRD section 9.4) and stores results
in SQLite (Dakshya's SqliteActionResultStore), so an action applied before a restart
is never written to Jira again.
"""
import os
from functools import lru_cache

from fastapi import HTTPException

from backend.db.result_store import SqliteActionResultStore
from backend.jira.config import ConfigurationError, JiraConfig
from backend.jira.pool import get_shared_jira_client
from backend.jira.service import JiraIssueService


@lru_cache(maxsize=1)
def _build_service() -> JiraIssueService:
    config = JiraConfig.from_env()
    config.validate_credentials()
    return JiraIssueService(config, get_shared_jira_client(config), result_store=SqliteActionResultStore())


def get_jira_service() -> JiraIssueService:
    if os.getenv("JIRA_MODE", "").lower() != "real":
        raise HTTPException(503, detail={
            "code": "JIRA_NOT_CONFIGURED",
            "message": "Jira is not connected. Set JIRA_MODE=real and the Jira settings in .env."})
    try:
        return _build_service()
    except ConfigurationError as exc:  # the message names the missing settings, never their values
        raise HTTPException(503, detail={"code": "JIRA_NOT_CONFIGURED", "message": str(exc)})
