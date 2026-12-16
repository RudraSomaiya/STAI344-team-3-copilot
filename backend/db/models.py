"""Data Models for SQLite Records (PRD v1.1 §9.5).

Represents Meeting, Action, Result, TeamsPost, Integration, and
ProjectTeamsChannel records matching PRD Sections 7.1, 7.4, and 9.5.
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
    meeting_type: str = "other"  # 'standup', 'sprint_planning', 'sprint_review', 'retrospective', 'other'
    source: str = "manual"  # 'wispr_flow', 'manual'
    source_note_id: Optional[str] = None
    model: Optional[str] = None
    created_at: str = ""
    error: Optional[str] = None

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
            meeting_type=row["meeting_type"] if "meeting_type" in keys else "other",
            source=row["source"] if "source" in keys else "manual",
            source_note_id=row["source_note_id"] if "source_note_id" in keys else None,
            model=row["model"],
            created_at=row["created_at"],
            error=row["error"],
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
class TeamsPostRecord:
    id: str
    meeting_id: str
    team_id: str
    channel_id: str
    message_id: Optional[str] = None
    web_url: Optional[str] = None
    posted_by: Optional[str] = None
    posted_at: str = ""
    status: str = "sent"  # 'sending', 'sent', 'unconfirmed', 'failed'
    safe_error_code: Optional[str] = None
    details: Optional[str] = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> TeamsPostRecord:
        keys = row.keys()
        return cls(
            id=row["id"],
            meeting_id=row["meeting_id"],
            team_id=row["team_id"],
            channel_id=row["channel_id"],
            message_id=row["message_id"],
            web_url=row["web_url"],
            posted_by=row["posted_by"],
            posted_at=row["posted_at"],
            status=row["status"] if "status" in keys else "sent",
            safe_error_code=row["safe_error_code"],
            details=row["details"],
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TeamsChannelRecord:
    channel_id: str
    team_id: str
    team_name: str
    channel_name: str
    encrypted_webhook_url: str
    added_by: Optional[str] = None
    added_at: str = ""

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> TeamsChannelRecord:
        return cls(
            channel_id=row["channel_id"],
            team_id=row["team_id"],
            team_name=row["team_name"],
            channel_name=row["channel_name"],
            encrypted_webhook_url=row["encrypted_webhook_url"],
            added_by=row["added_by"],
            added_at=row["added_at"],
        )

    def to_public_dict(self) -> Dict[str, Any]:
        """Safe API representation omitting the encrypted webhook URL."""
        return {
            "channel_id": self.channel_id,
            "team_id": self.team_id,
            "team_name": self.team_name,
            "channel_name": self.channel_name,
            "added_by": self.added_by,
            "added_at": self.added_at,
        }

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class IntegrationRecord:
    service: str  # 'wispr_flow' | 'microsoft'
    connected_account: Optional[str] = None
    encrypted_tokens: Optional[str] = None
    expires_at: Optional[str] = None
    updated_at: str = ""

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> IntegrationRecord:
        return cls(
            service=row["service"],
            connected_account=row["connected_account"],
            encrypted_tokens=row["encrypted_tokens"],
            expires_at=row["expires_at"],
            updated_at=row["updated_at"],
        )

    @property
    def is_connected(self) -> bool:
        return bool(self.encrypted_tokens)

    def to_public_dict(self) -> Dict[str, Any]:
        """Safe API representation omitting encrypted token ciphertext."""
        return {
            "service": self.service,
            "connected": self.is_connected,
            "connected_account": self.connected_account,
            "expires_at": self.expires_at,
            "updated_at": self.updated_at,
        }

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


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
            team_name=row["team_name"],
            channel_id=row["channel_id"],
            channel_name=row["channel_name"],
            updated_at=row["updated_at"],
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
