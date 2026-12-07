"""Data Models for SQLite Records (PRD §9.5).

Represents Meeting, Action, and Result records matching PRD Section 7.1 and 9.5.
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional


@dataclass
class MeetingRecord:
    id: str
    title: str
    meeting_date: str
    project_key: str
    transcript: str
    status: str  # 'processing', 'ready', 'applied', 'failed'
    model: Optional[str] = None
    created_at: str = ""
    error: Optional[str] = None
    meeting_type: str = "standup"
    source: str = "manual"
    source_note_id: Optional[str] = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> MeetingRecord:
        keys = row.keys()
        return cls(
            id=row["id"],
            title=row["title"],
            meeting_date=row["meeting_date"],
            project_key=row["project_key"],
            transcript=row["transcript"],
            status=row["status"],
            model=row["model"],
            created_at=row["created_at"],
            error=row["error"],
            meeting_type=row["meeting_type"] if "meeting_type" in keys and row["meeting_type"] else "standup",
            source=row["source"] if "source" in keys and row["source"] else "manual",
            source_note_id=row["source_note_id"] if "source_note_id" in keys else None,
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ActionRecord:
    id: str
    meeting_id: str
    evidence: str
    type: str  # 'create', 'update', 'transition', 'flag_blocker'
    issue_key: Optional[str] = None
    summary: Optional[str] = None
    description: Optional[str] = None
    assignee: Optional[str] = None
    target_status: Optional[str] = None
    blocker: Optional[str] = None
    state: str = "pending"  # 'pending', 'approved', 'rejected', 'applied', 'failed'
    problem_reason: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> ActionRecord:
        return cls(
            id=row["id"],
            meeting_id=row["meeting_id"],
            evidence=row["evidence"],
            type=row["type"],
            issue_key=row["issue_key"],
            summary=row["summary"],
            description=row["description"],
            assignee=row["assignee"],
            target_status=row["target_status"],
            blocker=row["blocker"],
            state=row["state"],
            problem_reason=row["problem_reason"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ResultRecord:
    action_id: str
    outcome: str  # 'success', 'failed'
    jira_key: Optional[str] = None
    jira_url: Optional[str] = None
    safe_error_code: Optional[str] = None
    applied_at: str = ""
    details: Optional[str] = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> ResultRecord:
        return cls(
            action_id=row["action_id"],
            outcome=row["outcome"],
            jira_key=row["jira_key"],
            jira_url=row["jira_url"],
            safe_error_code=row["safe_error_code"],
            applied_at=row["applied_at"],
            details=row["details"],
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class IntegrationRecord:
    provider: str
    access_token_enc: Optional[str] = None
    refresh_token_enc: Optional[str] = None
    expires_at: Optional[str] = None
    account_label: Optional[str] = None
    updated_at: str = ""

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> IntegrationRecord:
        return cls(
            provider=row["provider"],
            access_token_enc=row["access_token_enc"],
            refresh_token_enc=row["refresh_token_enc"],
            expires_at=row["expires_at"],
            account_label=row["account_label"],
            updated_at=row["updated_at"],
        )


@dataclass
class ProjectTeamsChannelRecord:
    project_key: str
    team_id: str
    channel_id: str
    team_name: Optional[str] = None
    channel_name: Optional[str] = None
    updated_at: str = ""

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> ProjectTeamsChannelRecord:
        return cls(
            project_key=row["project_key"],
            team_id=row["team_id"],
            channel_id=row["channel_id"],
            team_name=row["team_name"],
            channel_name=row["channel_name"],
            updated_at=row["updated_at"],
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TeamsPostRecord:
    id: str
    meeting_id: str
    team_id: str
    channel_id: str
    message_id: Optional[str] = None
    web_url: Optional[str] = None
    posted_by: Optional[str] = None
    posted_at: str = ""
    safe_error_code: Optional[str] = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> TeamsPostRecord:
        return cls(
            id=row["id"],
            meeting_id=row["meeting_id"],
            team_id=row["team_id"],
            channel_id=row["channel_id"],
            message_id=row["message_id"],
            web_url=row["web_url"],
            posted_by=row["posted_by"],
            posted_at=row["posted_at"],
            safe_error_code=row["safe_error_code"],
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
