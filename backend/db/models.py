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

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> MeetingRecord:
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
