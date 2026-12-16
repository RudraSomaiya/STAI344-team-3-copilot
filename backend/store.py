"""Meetings, actions and results live in Dakshya's SQLite layer (backend/db, PRD section 9.5).
This module adds the few things the API needs on top of it."""
import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from backend.db.connection import get_db_connection
from backend.db.models import ActionRecord, MeetingRecord, ResultRecord
from backend.db.repository import DarnDatabase
from backend.rules import tickets_by_key
from backend.tickets import get_open_tickets

ACTION_FIELDS = ("evidence", "type", "issue_key", "summary", "description",
                 "assignee", "target_status", "blocker")
VALID_TYPES = {"create", "update", "transition", "flag_blocker"}
VALID_STATUSES = {"To Do", "In Progress", "In Review", "Done"}

# The open tickets a meeting was analysed against, so edits are checked against the same list.
# Kept in memory. After a restart they are read from Jira again, the first time they are needed.
_snapshots: Dict[str, Dict[str, dict]] = {}


def get_db() -> DarnDatabase:
    return DarnDatabase()


def save_snapshot(meeting_id: str, tickets: Dict[str, dict]) -> None:
    _snapshots[meeting_id] = tickets


def get_snapshot(meeting: MeetingRecord) -> Dict[str, dict]:
    if meeting.id not in _snapshots:
        _snapshots[meeting.id] = tickets_by_key(get_open_tickets(meeting.project_key))
    return _snapshots[meeting.id]


def _text(value: Any) -> Optional[str]:
    return None if value is None else str(value)


def save_problem(db: DarnDatabase, meeting_id: str, raw: dict, reason: str) -> None:
    """An action the checks rejected is stored as a rejected action with its reason (PRD 9.5)."""
    if raw.get("type") not in VALID_TYPES:
        return
    status = raw.get("target_status")
    db.create_action(
        meeting_id, evidence=str(raw.get("evidence") or ""), type=raw["type"],
        issue_key=_text(raw.get("issue_key")), summary=_text(raw.get("summary")),
        description=_text(raw.get("description")), assignee=_text(raw.get("assignee")),
        target_status=status if status in VALID_STATUSES else None,
        blocker=_text(raw.get("blocker")), state="rejected", problem_reason=reason[:500])


def set_issue_key(db: DarnDatabase, action_id: str, issue_key: str) -> None:
    """The repository cannot change the ticket key of an action, so this does it."""
    with get_db_connection(db.db_path) as conn:
        conn.execute("UPDATE actions SET issue_key = ?, updated_at = ? WHERE id = ?",
                     (issue_key.strip().upper(), datetime.now(timezone.utc).isoformat(), action_id))


def action_view(record: ActionRecord) -> dict:
    return {"id": record.id, "meeting_id": record.meeting_id, "state": record.state,
            **{name: getattr(record, name) for name in ACTION_FIELDS}}


def result_view(record: ResultRecord, action_type: str) -> dict:
    try:
        details = json.loads(record.details) if record.details else {}
    except ValueError:
        details = {}
    failed = record.outcome != "success"
    return {
        "action_id": record.action_id,
        "action_type": details.get("action_type") or action_type,
        "outcome": record.outcome,
        "jira_key": record.jira_key,
        "jira_url": record.jira_url,
        "verified_readback": bool(details.get("verified_readback", not failed)),
        "error": (str(details.get("error") or "")[:300] or None) if failed else None,
        "safe_error_code": record.safe_error_code if failed else None,
        "applied_at": record.applied_at,
    }


def meeting_detail(db: DarnDatabase, meeting: MeetingRecord) -> dict:
    records = db.list_actions_for_meeting(meeting.id)
    types = {a.id: a.type for a in records}
    actions = [action_view(a) for a in records if not a.problem_reason]
    problems = [
        {"action": {n: getattr(a, n) for n in ACTION_FIELDS}, "reason": a.problem_reason}
        for a in records if a.problem_reason
    ]
    nothing = (
        meeting.status == "ready"
        and not actions
        and not problems
        and not meeting.error
    )
    teams_posts = [
        {
            "id": p.id,
            "meeting_id": p.meeting_id,
            "team_id": p.team_id,
            "channel_id": p.channel_id,
            "message_id": p.message_id,
            "web_url": p.web_url,
            "posted_by": p.posted_by,
            "posted_at": p.posted_at,
            "status": p.status,
            "safe_error_code": p.safe_error_code,
        }
        for p in db.list_teams_posts_for_meeting(meeting.id)
    ]
    # Latest successful post for Results reload (or null).
    teams_post = None
    for post in reversed(teams_posts):
        if not post.get("safe_error_code") and (post.get("web_url") or post.get("message_id")):
            teams_post = post
            break
    return {
        "id": meeting.id,
        "title": meeting.title,
        "meeting_date": meeting.meeting_date,
        "project_key": meeting.project_key,
        "status": meeting.status,
        "meeting_type": getattr(meeting, "meeting_type", None) or "standup",
        "source": getattr(meeting, "source", None) or "manual",
        "source_note_id": getattr(meeting, "source_note_id", None),
        "transcript": meeting.transcript,
        "model": meeting.model,
        "error": meeting.error,
        "message": (
            "Nothing actionable was found in the notes. Nothing will be written to Jira."
            if nothing else None
        ),
        "actions": actions,
        "problems": problems,
        "results": [
            result_view(r, types.get(r.action_id, "unknown"))
            for r in db.list_results_for_meeting(meeting.id)
        ],
        "teams_posts": teams_posts,
        "teams_post": teams_post,
    }
