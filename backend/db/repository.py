"""SQLite Data Access Repositories (PRD §9.3 & §9.5).

Implements thread-safe CRUD operations for Meetings, Actions, and Results,
enforcing PRD state machines and business rules.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from backend.db.connection import get_db_connection, init_db
from backend.db.crypto import decrypt_tokens, encrypt_tokens
from backend.db.models import (
    ActionRecord,
    IntegrationRecord,
    MeetingRecord,
    ProjectTeamsChannelRecord,
    ResultRecord,
    TeamsPostRecord,
)

VALID_MEETING_STATUSES = {"processing", "ready", "applied", "failed"}
VALID_MEETING_TYPES = {"standup", "sprint_planning", "sprint_review", "retrospective", "other"}
VALID_MEETING_SOURCES = {"wispr_flow", "manual"}
VALID_ACTION_TYPES = {"create", "update", "transition", "flag_blocker"}
VALID_ACTION_STATES = {"pending", "approved", "rejected", "applied", "failed"}
VALID_TARGET_STATUSES = {"To Do", "In Progress", "In Review", "Done"}
VALID_INTEGRATION_SERVICES = {"wispr_flow", "microsoft"}


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DarnDatabase:
    """Thread-safe SQLite database manager and repository interface."""

    def __init__(self, db_path: Optional[Union[str, Path]] = None, auto_init: bool = True) -> None:
        self.db_path = db_path
        if auto_init:
            init_db(self.db_path)

    # -------------------------------------------------------------------------
    # Meetings
    # -------------------------------------------------------------------------

    def create_meeting(
        self,
        title: str,
        meeting_date: str,
        project_key: str,
        transcript: str,
        status: str = "processing",
        model: Optional[str] = None,
        error: Optional[str] = None,
        meeting_id: Optional[str] = None,
        meeting_type: str = "other",
        source: str = "manual",
        source_note_id: Optional[str] = None,
    ) -> MeetingRecord:
        """Create a new meeting record."""
        if status not in VALID_MEETING_STATUSES:
            raise ValueError(f"Invalid meeting status '{status}'. Must be one of {VALID_MEETING_STATUSES}.")
        clean_type = (meeting_type or "other").strip().lower()
        if clean_type not in VALID_MEETING_TYPES:
            raise ValueError(f"Invalid meeting_type '{meeting_type}'. Must be one of {VALID_MEETING_TYPES}.")
        clean_source = (source or "manual").strip().lower()
        if clean_source not in VALID_MEETING_SOURCES:
            raise ValueError(f"Invalid meeting source '{source}'. Must be one of {VALID_MEETING_SOURCES}.")

        mid = (meeting_id or f"meet_{uuid.uuid4().hex[:12]}").strip()
        created_at = _utcnow_iso()
        note_id = source_note_id.strip() if source_note_id and source_note_id.strip() else None

        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO meetings (
                    id, title, meeting_type, meeting_date, project_key,
                    transcript, source, source_note_id, status, model, created_at, error
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mid, title.strip(), clean_type, meeting_date.strip(),
                    project_key.strip().upper(), transcript, clean_source, note_id,
                    status, model, created_at, error,
                ),
            )

        meeting = self.get_meeting(mid)
        if meeting is None:
            raise RuntimeError(f"Failed to retrieve created meeting {mid}")
        return meeting

    def find_meeting_by_source_note_id(self, source_note_id: str) -> Optional[MeetingRecord]:
        """Return the most recent meeting imported from a given Wispr Flow note ID."""
        clean_note_id = (source_note_id or "").strip()
        if not clean_note_id:
            return None
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                SELECT * FROM meetings
                WHERE source_note_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT 1
                """,
                (clean_note_id,),
            )
            row = cursor.fetchone()
            return MeetingRecord.from_row(row) if row is not None else None

    def get_meeting(self, meeting_id: str) -> Optional[MeetingRecord]:
        """Fetch a single meeting by its ID."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id.strip(),))
            row = cursor.fetchone()
            if row is None:
                return None
            return MeetingRecord.from_row(row)

    def list_meetings(self) -> List[MeetingRecord]:
        """List all past meetings ordered by creation time descending (History view)."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM meetings ORDER BY created_at DESC, rowid DESC")
            return [MeetingRecord.from_row(r) for r in cursor.fetchall()]

    def update_meeting_status(
        self,
        meeting_id: str,
        status: str,
        model: Optional[str] = None,
        error: Optional[str] = None,
    ) -> Optional[MeetingRecord]:
        """Update a meeting's lifecycle status, model name, and error message."""
        if status not in VALID_MEETING_STATUSES:
            raise ValueError(f"Invalid meeting status '{status}'. Must be one of {VALID_MEETING_STATUSES}.")

        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE meetings
                SET status = ?,
                    model = COALESCE(?, model),
                    error = ?
                WHERE id = ?
                """,
                (status, model, error, meeting_id.strip()),
            )

        return self.get_meeting(meeting_id)

    def delete_meeting(self, meeting_id: str) -> bool:
        """Delete a meeting and cascade delete all associated actions and results."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM meetings WHERE id = ?", (meeting_id.strip(),))
            return cursor.rowcount > 0

    # -------------------------------------------------------------------------
    # Actions
    # -------------------------------------------------------------------------

    def create_action(
        self,
        meeting_id: str,
        evidence: str,
        type: str,
        issue_key: Optional[str] = None,
        summary: Optional[str] = None,
        description: Optional[str] = None,
        assignee: Optional[str] = None,
        target_status: Optional[str] = None,
        blocker: Optional[str] = None,
        state: str = "pending",
        problem_reason: Optional[str] = None,
        action_id: Optional[str] = None,
    ) -> ActionRecord:
        """Insert a single proposed action linked to a meeting."""
        if type not in VALID_ACTION_TYPES:
            raise ValueError(f"Invalid action type '{type}'. Must be one of {VALID_ACTION_TYPES}.")
        if state not in VALID_ACTION_STATES:
            raise ValueError(f"Invalid action state '{state}'. Must be one of {VALID_ACTION_STATES}.")
        if target_status and target_status not in VALID_TARGET_STATUSES:
            raise ValueError(f"Invalid target_status '{target_status}'. Must be one of {VALID_TARGET_STATUSES}.")

        aid = (action_id or f"act_{uuid.uuid4().hex[:12]}").strip()
        now = _utcnow_iso()

        clean_issue_key = issue_key.strip().upper() if issue_key else None
        clean_summary = summary.strip() if summary else None
        clean_assignee = assignee.strip() if assignee else None

        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO actions (
                    id, meeting_id, evidence, type, issue_key, summary, description,
                    assignee, target_status, blocker, state, problem_reason, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    aid, meeting_id.strip(), evidence.strip(), type, clean_issue_key,
                    clean_summary, description, clean_assignee, target_status, blocker,
                    state, problem_reason, now, now
                ),
            )

        action = self.get_action(aid)
        if action is None:
            raise RuntimeError(f"Failed to retrieve created action {aid}")
        return action

    def create_actions_batch(
        self,
        meeting_id: str,
        actions_data: List[Dict[str, Any]],
    ) -> List[ActionRecord]:
        """Insert a batch of actions in a single atomic transaction."""
        created_records: List[ActionRecord] = []
        now = _utcnow_iso()

        with get_db_connection(self.db_path) as conn:
            for item in actions_data:
                aid = (item.get("id") or f"act_{uuid.uuid4().hex[:12]}").strip()
                atype = item.get("type", "create")
                astate = item.get("state", "pending")
                tstatus = item.get("target_status")

                if atype not in VALID_ACTION_TYPES:
                    raise ValueError(f"Invalid action type '{atype}'")
                if astate not in VALID_ACTION_STATES:
                    raise ValueError(f"Invalid action state '{astate}'")
                if tstatus and tstatus not in VALID_TARGET_STATUSES:
                    raise ValueError(f"Invalid target_status '{tstatus}'")

                conn.execute(
                    """
                    INSERT INTO actions (
                        id, meeting_id, evidence, type, issue_key, summary, description,
                        assignee, target_status, blocker, state, problem_reason, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        aid, meeting_id.strip(), item.get("evidence", "").strip(),
                        atype, item.get("issue_key"), item.get("summary"),
                        item.get("description"), item.get("assignee"),
                        tstatus, item.get("blocker"), astate,
                        item.get("problem_reason"), now, now
                    ),
                )

        return self.list_actions_for_meeting(meeting_id)

    def get_action(self, action_id: str) -> Optional[ActionRecord]:
        """Fetch a single action by its ID."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM actions WHERE id = ?", (action_id.strip(),))
            row = cursor.fetchone()
            if row is None:
                return None
            return ActionRecord.from_row(row)

    def list_actions_for_meeting(
        self,
        meeting_id: str,
        state: Optional[str] = None,
        include_rejected: bool = True,
    ) -> List[ActionRecord]:
        """List actions for a given meeting, optionally filtered by state."""
        query = "SELECT * FROM actions WHERE meeting_id = ?"
        params: List[Any] = [meeting_id.strip()]

        if state:
            query += " AND state = ?"
            params.append(state)
        elif not include_rejected:
            query += " AND state != 'rejected'"

        query += " ORDER BY created_at ASC, rowid ASC"

        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(query, tuple(params))
            return [ActionRecord.from_row(r) for r in cursor.fetchall()]

    def update_action_state(self, action_id: str, state: str) -> Optional[ActionRecord]:
        """Transition an action's review state (e.g. approve, reject)."""
        if state not in VALID_ACTION_STATES:
            raise ValueError(f"Invalid action state '{state}'. Must be one of {VALID_ACTION_STATES}.")

        now = _utcnow_iso()
        with get_db_connection(self.db_path) as conn:
            conn.execute(
                "UPDATE actions SET state = ?, updated_at = ? WHERE id = ?",
                (state, now, action_id.strip()),
            )

        return self.get_action(action_id)

    def update_action_fields(
        self,
        action_id: str,
        summary: Optional[str] = None,
        description: Optional[str] = None,
        assignee: Optional[str] = None,
        target_status: Optional[str] = None,
        blocker: Optional[str] = None,
    ) -> Optional[ActionRecord]:
        """
        Edit allowed fields of an action (PRD §9.3 & §13).

        CRITICAL PRD §13 RULE:
        'Action edited after approval: Approval is cleared and must be given again.'
        If an action was 'approved' before being edited, its state resets to 'pending'.
        """
        existing = self.get_action(action_id)
        if existing is None:
            return None

        if target_status and target_status not in VALID_TARGET_STATUSES:
            raise ValueError(f"Invalid target_status '{target_status}'. Must be one of {VALID_TARGET_STATUSES}.")

        new_state = existing.state
        if existing.state == "approved":
            new_state = "pending"  # Clear approval per PRD §13

        new_summary = summary.strip() if summary is not None else existing.summary
        new_description = description if description is not None else existing.description
        new_assignee = assignee.strip() if assignee is not None else existing.assignee
        new_target_status = target_status if target_status is not None else existing.target_status
        new_blocker = blocker.strip() if blocker is not None else existing.blocker
        now = _utcnow_iso()

        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE actions
                SET summary = ?,
                    description = ?,
                    assignee = ?,
                    target_status = ?,
                    blocker = ?,
                    state = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (new_summary, new_description, new_assignee, new_target_status, new_blocker, new_state, now, action_id.strip()),
            )

        return self.get_action(action_id)

    # -------------------------------------------------------------------------
    # Results
    # -------------------------------------------------------------------------

    def save_result(
        self,
        action_id: str,
        outcome: str,
        jira_key: Optional[str] = None,
        jira_url: Optional[str] = None,
        safe_error_code: Optional[str] = None,
        details: Optional[Union[str, Dict[str, Any]]] = None,
        applied_at: Optional[str] = None,
    ) -> ResultRecord:
        """
        Save an execution result and update the action's terminal state.

        - If outcome is 'success', action state -> 'applied'
        - If outcome is 'failed', action state -> 'failed'
        """
        if outcome not in ("success", "failed"):
            raise ValueError("Outcome must be 'success' or 'failed'.")

        applied_ts = applied_at or _utcnow_iso()
        details_str = json.dumps(details) if isinstance(details, dict) else details

        with get_db_connection(self.db_path) as conn:
            # 1. Insert or replace result record
            conn.execute(
                """
                INSERT OR REPLACE INTO results (
                    action_id, outcome, jira_key, jira_url, safe_error_code, applied_at, details
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    action_id.strip(), outcome, jira_key.strip().upper() if jira_key else None,
                    jira_url, safe_error_code, applied_ts, details_str
                ),
            )

            # 2. Update action terminal state
            terminal_state = "applied" if outcome == "success" else "failed"
            conn.execute(
                "UPDATE actions SET state = ?, updated_at = ? WHERE id = ?",
                (terminal_state, applied_ts, action_id.strip()),
            )

        result = self.get_result(action_id)
        if result is None:
            raise RuntimeError(f"Failed to retrieve saved result for action {action_id}")
        return result

    def get_result(self, action_id: str) -> Optional[ResultRecord]:
        """Fetch an execution result by its associated action ID."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM results WHERE action_id = ?", (action_id.strip(),))
            row = cursor.fetchone()
            if row is None:
                return None
            return ResultRecord.from_row(row)

    def list_results_for_meeting(self, meeting_id: str) -> List[ResultRecord]:
        """Fetch all execution results for actions belonging to a given meeting."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                SELECT r.* FROM results r
                JOIN actions a ON r.action_id = a.id
                WHERE a.meeting_id = ?
                ORDER BY r.applied_at ASC
                """,
                (meeting_id.strip(),),
            )
            return [ResultRecord.from_row(row) for row in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Microsoft Teams Posts (PRD v1.1 §9.5 & §11.2)
    # -------------------------------------------------------------------------

    def save_teams_post(
        self,
        meeting_id: str,
        team_id: str,
        channel_id: str,
        message_id: Optional[str] = None,
        web_url: Optional[str] = None,
        posted_by: Optional[str] = None,
        safe_error_code: Optional[str] = None,
        details: Optional[Union[str, Dict[str, Any]]] = None,
        posted_at: Optional[str] = None,
        post_id: Optional[str] = None,
        status: str = "sent",
    ) -> TeamsPostRecord:
        """Persist or update a Microsoft Teams post record (unique per meeting + channel)."""
        pid = (post_id or f"tpost_{uuid.uuid4().hex[:12]}").strip()
        ts = posted_at or _utcnow_iso()
        details_str = json.dumps(details) if isinstance(details, dict) else details

        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO teams_posts (
                    id, meeting_id, team_id, channel_id, message_id,
                    web_url, posted_by, posted_at, status, safe_error_code, details
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(meeting_id, channel_id) DO UPDATE SET
                    team_id = excluded.team_id,
                    message_id = excluded.message_id,
                    web_url = excluded.web_url,
                    posted_by = excluded.posted_by,
                    posted_at = excluded.posted_at,
                    status = excluded.status,
                    safe_error_code = excluded.safe_error_code,
                    details = excluded.details
                """,
                (
                    pid, meeting_id.strip(), team_id.strip(), channel_id.strip(),
                    message_id, web_url, posted_by, ts, status, safe_error_code, details_str,
                ),
            )

        rec = self.get_teams_post(meeting_id, channel_id)
        if rec is None:
            raise RuntimeError(f"Failed to retrieve saved Teams post for {meeting_id}/{channel_id}")
        return rec

    def claim_teams_post(
        self,
        meeting_id: str,
        team_id: str,
        channel_id: str,
        allow_unconfirmed: bool = False,
        posted_by: Optional[str] = None,
        stale_after_s: int = 120,
    ) -> "tuple[bool, TeamsPostRecord]":
        """Atomically take the right to post one meeting to one channel (PRD v1.2 §11.2).

        Returns (claimed, record). claimed is True only for the caller whose statement
        moved the row to 'sending', so two requests at once can never both post.
        A row stuck in 'sending' longer than stale_after_s (crash or restart mid-post)
        becomes 'unconfirmed': it may have been delivered, so it is never re-sent
        without the user's confirmation.
        """
        mid, cid = meeting_id.strip(), channel_id.strip()
        now = datetime.now(timezone.utc)
        cutoff = datetime.fromtimestamp(now.timestamp() - stale_after_s, tz=timezone.utc).isoformat()
        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE teams_posts
                SET status = 'unconfirmed', safe_error_code = 'TEAMS_POST_STALE'
                WHERE meeting_id = ? AND channel_id = ? AND status = 'sending' AND posted_at < ?
                """,
                (mid, cid, cutoff),
            )
            cur = conn.execute(
                """
                INSERT INTO teams_posts (
                    id, meeting_id, team_id, channel_id, message_id,
                    web_url, posted_by, posted_at, status, safe_error_code, details
                )
                VALUES (?, ?, ?, ?, NULL, NULL, ?, ?, 'sending', NULL, NULL)
                ON CONFLICT(meeting_id, channel_id) DO UPDATE SET
                    team_id = excluded.team_id,
                    message_id = NULL,
                    web_url = NULL,
                    posted_by = excluded.posted_by,
                    posted_at = excluded.posted_at,
                    status = 'sending',
                    safe_error_code = NULL,
                    details = NULL
                WHERE teams_posts.status = 'failed'
                   OR (teams_posts.status = 'unconfirmed' AND ?)
                """,
                (
                    f"tpost_{uuid.uuid4().hex[:12]}", mid, team_id.strip(), cid,
                    posted_by, now.isoformat(), 1 if allow_unconfirmed else 0,
                ),
            )
            claimed = cur.rowcount == 1

        rec = self.get_teams_post(mid, cid)
        if rec is None:
            raise RuntimeError(f"Failed to retrieve Teams post for {mid}/{cid}")
        return claimed, rec

    def get_teams_post(self, meeting_id: str, channel_id: str) -> Optional[TeamsPostRecord]:
        """Fetch an existing Teams post record for a given meeting and channel."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT * FROM teams_posts WHERE meeting_id = ? AND channel_id = ?",
                (meeting_id.strip(), channel_id.strip()),
            )
            row = cursor.fetchone()
            return TeamsPostRecord.from_row(row) if row is not None else None

    def list_teams_posts_for_meeting(self, meeting_id: str) -> List[TeamsPostRecord]:
        """List all Teams post records for a given meeting ordered chronologically."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT * FROM teams_posts WHERE meeting_id = ? ORDER BY posted_at ASC, rowid ASC",
                (meeting_id.strip(),),
            )
            return [TeamsPostRecord.from_row(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Integrations & Encrypted OAuth Tokens (PRD v1.1 §9.5 & §12)
    # -------------------------------------------------------------------------

    def save_integration_connection(
        self,
        service: str,
        connected_account: Optional[str],
        tokens: Dict[str, Any],
        expires_at: Optional[str] = None,
    ) -> IntegrationRecord:
        """Encrypt and persist connection details and OAuth tokens for Wispr Flow or Microsoft."""
        clean_service = service.strip().lower()
        if clean_service not in VALID_INTEGRATION_SERVICES:
            raise ValueError(f"Invalid service '{service}'. Must be one of {VALID_INTEGRATION_SERVICES}.")

        ciphertext = encrypt_tokens(tokens, db_path=self.db_path)
        updated_ts = _utcnow_iso()

        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO integrations (service, connected_account, encrypted_tokens, expires_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(service) DO UPDATE SET
                    connected_account = excluded.connected_account,
                    encrypted_tokens = excluded.encrypted_tokens,
                    expires_at = excluded.expires_at,
                    updated_at = excluded.updated_at
                """,
                (clean_service, connected_account, ciphertext, expires_at, updated_ts),
            )

        rec = self.get_integration(clean_service)
        if rec is None:
            raise RuntimeError(f"Failed to retrieve saved integration '{clean_service}'")
        return rec

    def get_integration(self, service: str) -> Optional[IntegrationRecord]:
        """Fetch integration metadata record for 'wispr_flow' or 'microsoft'."""
        clean_service = service.strip().lower()
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM integrations WHERE service = ?", (clean_service,))
            row = cursor.fetchone()
            return IntegrationRecord.from_row(row) if row is not None else None

    def get_integration_tokens(self, service: str) -> Optional[Dict[str, Any]]:
        """Decrypt and return the stored OAuth token dictionary for a connected service."""
        rec = self.get_integration(service)
        if rec is None or not rec.encrypted_tokens:
            return None
        return decrypt_tokens(rec.encrypted_tokens, db_path=self.db_path)

    def disconnect_integration(self, service: str) -> bool:
        """Revoke and delete stored credentials for a connected integration."""
        clean_service = service.strip().lower()
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM integrations WHERE service = ?", (clean_service,))
            return cursor.rowcount > 0

    def list_integrations(self) -> List[IntegrationRecord]:
        """List all integration connection records."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM integrations ORDER BY service ASC")
            return [IntegrationRecord.from_row(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Project Default Teams Channels (PRD v1.1 §9.3 & §9.5)
    # -------------------------------------------------------------------------

    def set_project_teams_channel(
        self,
        project_key: str,
        team_id: str,
        channel_id: str,
        team_name: Optional[str] = None,
        channel_name: Optional[str] = None,
    ) -> ProjectTeamsChannelRecord:
        """Save or update the default Teams team and channel for a Jira project."""
        clean_key = project_key.strip().upper()
        updated_ts = _utcnow_iso()

        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO project_teams_channels (project_key, team_id, team_name, channel_id, channel_name, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_key) DO UPDATE SET
                    team_id = excluded.team_id,
                    team_name = excluded.team_name,
                    channel_id = excluded.channel_id,
                    channel_name = excluded.channel_name,
                    updated_at = excluded.updated_at
                """,
                (clean_key, team_id.strip(), team_name, channel_id.strip(), channel_name, updated_ts),
            )

        rec = self.get_project_teams_channel(clean_key)
        if rec is None:
            raise RuntimeError(f"Failed to retrieve default Teams channel for project {clean_key}")
        return rec

    def get_project_teams_channel(self, project_key: str) -> Optional[ProjectTeamsChannelRecord]:
        """Fetch the default Teams team/channel saved for a Jira project."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT * FROM project_teams_channels WHERE project_key = ?",
                (project_key.strip().upper(),),
            )
            row = cursor.fetchone()
            return ProjectTeamsChannelRecord.from_row(row) if row is not None else None

    def list_project_teams_channels(self) -> List[ProjectTeamsChannelRecord]:
        """List all configured project default Teams channels."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM project_teams_channels ORDER BY project_key ASC")
            return [ProjectTeamsChannelRecord.from_row(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Saved Teams Workflows Webhook Channels (PRD v1.2 §9.3 & §9.5)
    # -------------------------------------------------------------------------

    def add_teams_channel(
        self,
        team_name: str,
        channel_name: str,
        webhook_url: str,
        added_by: Optional[str] = None,
        channel_id: Optional[str] = None,
        team_id: Optional[str] = None,
    ) -> "TeamsChannelRecord":
        """Save a Teams Workflows webhook channel with encrypted URL."""
        from backend.db.models import TeamsChannelRecord

        clean_team = team_name.strip()
        clean_channel = channel_name.strip()
        tid = (team_id or f"team_{clean_team.lower().replace(' ', '_')[:24]}").strip()
        cid = (channel_id or f"chan_{uuid.uuid4().hex[:12]}").strip()
        ts = _utcnow_iso()
        ciphertext = encrypt_tokens({"webhook_url": webhook_url.strip()}, db_path=self.db_path)

        with get_db_connection(self.db_path) as conn:
            # Reuse existing team_id if a channel with the same team_name already exists
            if team_id is None:
                row = conn.execute(
                    "SELECT team_id FROM teams_channels WHERE LOWER(team_name) = LOWER(?) LIMIT 1",
                    (clean_team,),
                ).fetchone()
                if row is not None:
                    tid = row["team_id"]

            conn.execute(
                """
                INSERT INTO teams_channels (
                    channel_id, team_id, team_name, channel_name,
                    encrypted_webhook_url, added_by, added_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(channel_id) DO UPDATE SET
                    team_id = excluded.team_id,
                    team_name = excluded.team_name,
                    channel_name = excluded.channel_name,
                    encrypted_webhook_url = excluded.encrypted_webhook_url,
                    added_by = excluded.added_by,
                    added_at = excluded.added_at
                """,
                (cid, tid, clean_team, clean_channel, ciphertext, added_by, ts),
            )

        rec = self.get_teams_channel(cid)
        if rec is None:
            raise RuntimeError(f"Failed to retrieve saved Teams channel {cid}")
        return rec

    def list_teams_channels(self, team_id: Optional[str] = None) -> List["TeamsChannelRecord"]:
        """List saved Teams webhook channels, optionally filtered by team_id."""
        from backend.db.models import TeamsChannelRecord

        with get_db_connection(self.db_path) as conn:
            if team_id:
                cursor = conn.execute(
                    "SELECT * FROM teams_channels WHERE team_id = ? ORDER BY channel_name ASC",
                    (team_id.strip(),),
                )
            else:
                cursor = conn.execute("SELECT * FROM teams_channels ORDER BY team_name ASC, channel_name ASC")
            return [TeamsChannelRecord.from_row(r) for r in cursor.fetchall()]

    def get_teams_channel(self, channel_id: str) -> Optional["TeamsChannelRecord"]:
        """Fetch a saved Teams channel record by channel_id."""
        from backend.db.models import TeamsChannelRecord

        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT * FROM teams_channels WHERE channel_id = ?",
                (channel_id.strip(),),
            )
            row = cursor.fetchone()
            return TeamsChannelRecord.from_row(row) if row is not None else None

    def get_teams_channel_webhook_url(self, channel_id: str) -> Optional[str]:
        """Decrypt and return the webhook URL for a saved Teams channel."""
        rec = self.get_teams_channel(channel_id)
        if rec is None or not rec.encrypted_webhook_url:
            return None
        data = decrypt_tokens(rec.encrypted_webhook_url, db_path=self.db_path)
        url = data.get("webhook_url")
        return str(url).strip() if url else None

    def delete_teams_channel(self, channel_id: str) -> bool:
        """Delete a saved Teams channel; past teams_posts records remain untouched."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                "DELETE FROM teams_channels WHERE channel_id = ?",
                (channel_id.strip(),),
            )
            return cursor.rowcount > 0
