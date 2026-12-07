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
from backend.db.crypto import decrypt_secret, encrypt_secret
from backend.db.models import (
    ActionRecord,
    IntegrationRecord,
    MeetingRecord,
    ProjectTeamsChannelRecord,
    ResultRecord,
    TeamsPostRecord,
)

VALID_MEETING_STATUSES = {"processing", "ready", "applied", "failed"}
VALID_ACTION_TYPES = {"create", "update", "transition", "flag_blocker"}
VALID_ACTION_STATES = {"pending", "approved", "rejected", "applied", "failed"}
VALID_TARGET_STATUSES = {"To Do", "In Progress", "In Review", "Done"}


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
        meeting_type: str = "standup",
        source: str = "manual",
        source_note_id: Optional[str] = None,
    ) -> MeetingRecord:
        """Create a new meeting record."""
        if status not in VALID_MEETING_STATUSES:
            raise ValueError(f"Invalid meeting status '{status}'. Must be one of {VALID_MEETING_STATUSES}.")

        mid = (meeting_id or f"meet_{uuid.uuid4().hex[:12]}").strip()
        created_at = _utcnow_iso()
        note_id = (source_note_id or "").strip() or None

        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO meetings (
                    id, title, meeting_date, project_key, transcript, status, model, created_at, error,
                    meeting_type, source, source_note_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mid, title.strip(), meeting_date.strip(), project_key.strip().upper(), transcript,
                    status, model, created_at, error, meeting_type, source, note_id,
                ),
            )

        meeting = self.get_meeting(mid)
        if meeting is None:
            raise RuntimeError(f"Failed to retrieve created meeting {mid}")
        return meeting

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
            cursor = conn.execute("SELECT * FROM meetings ORDER BY created_at DESC")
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

        query += " ORDER BY created_at ASC"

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
    # Integrations / Teams (PRD 1.1 — minimal store for Arya's Teams routes)
    # -------------------------------------------------------------------------

    def get_integration(self, provider: str) -> Optional[IntegrationRecord]:
        with get_db_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM integrations WHERE provider = ?", (provider.strip(),)
            ).fetchone()
            return IntegrationRecord.from_row(row) if row else None

    def save_integration_tokens(
        self,
        provider: str,
        access_token: str,
        refresh_token: Optional[str] = None,
        expires_at: Optional[str] = None,
        account_label: Optional[str] = None,
    ) -> IntegrationRecord:
        now = _utcnow_iso()
        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO integrations (
                    provider, access_token_enc, refresh_token_enc, expires_at, account_label, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(provider) DO UPDATE SET
                    access_token_enc = excluded.access_token_enc,
                    refresh_token_enc = excluded.refresh_token_enc,
                    expires_at = excluded.expires_at,
                    account_label = excluded.account_label,
                    updated_at = excluded.updated_at
                """,
                (
                    provider.strip(),
                    encrypt_secret(access_token),
                    encrypt_secret(refresh_token),
                    expires_at,
                    account_label,
                    now,
                ),
            )
        record = self.get_integration(provider)
        if record is None:
            raise RuntimeError(f"Failed to save integration {provider}")
        return record

    def get_integration_tokens(self, provider: str) -> Optional[Dict[str, Optional[str]]]:
        record = self.get_integration(provider)
        if record is None or not record.access_token_enc:
            return None
        return {
            "access_token": decrypt_secret(record.access_token_enc),
            "refresh_token": decrypt_secret(record.refresh_token_enc),
            "expires_at": record.expires_at,
            "account_label": record.account_label,
        }

    def revoke_integration(self, provider: str) -> bool:
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                "DELETE FROM integrations WHERE provider = ?", (provider.strip(),)
            )
            return cursor.rowcount > 0

    def get_project_teams_channel(self, project_key: str) -> Optional[ProjectTeamsChannelRecord]:
        with get_db_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM project_teams_channels WHERE project_key = ?",
                (project_key.strip().upper(),),
            ).fetchone()
            return ProjectTeamsChannelRecord.from_row(row) if row else None

    def list_project_teams_channels(self) -> List[ProjectTeamsChannelRecord]:
        with get_db_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM project_teams_channels ORDER BY project_key ASC"
            ).fetchall()
            return [ProjectTeamsChannelRecord.from_row(r) for r in rows]

    def set_project_teams_channel(
        self,
        project_key: str,
        team_id: str,
        channel_id: str,
        team_name: Optional[str] = None,
        channel_name: Optional[str] = None,
    ) -> ProjectTeamsChannelRecord:
        now = _utcnow_iso()
        key = project_key.strip().upper()
        with get_db_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO project_teams_channels (
                    project_key, team_id, channel_id, team_name, channel_name, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_key) DO UPDATE SET
                    team_id = excluded.team_id,
                    channel_id = excluded.channel_id,
                    team_name = excluded.team_name,
                    channel_name = excluded.channel_name,
                    updated_at = excluded.updated_at
                """,
                (key, team_id.strip(), channel_id.strip(), team_name, channel_name, now),
            )
        record = self.get_project_teams_channel(key)
        if record is None:
            raise RuntimeError(f"Failed to save Teams channel for {key}")
        return record

    def get_teams_post(self, meeting_id: str, channel_id: str) -> Optional[TeamsPostRecord]:
        with get_db_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT * FROM teams_posts
                WHERE meeting_id = ? AND channel_id = ?
                """,
                (meeting_id.strip(), channel_id.strip()),
            ).fetchone()
            return TeamsPostRecord.from_row(row) if row else None

    def save_teams_post(
        self,
        meeting_id: str,
        team_id: str,
        channel_id: str,
        message_id: Optional[str] = None,
        web_url: Optional[str] = None,
        posted_by: Optional[str] = None,
        safe_error_code: Optional[str] = None,
        post_id: Optional[str] = None,
    ) -> TeamsPostRecord:
        pid = (post_id or f"tpost_{uuid.uuid4().hex[:12]}").strip()
        now = _utcnow_iso()
        with get_db_connection(self.db_path) as conn:
            existing = conn.execute(
                "SELECT id FROM teams_posts WHERE meeting_id = ? AND channel_id = ?",
                (meeting_id.strip(), channel_id.strip()),
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE teams_posts
                    SET team_id = ?, message_id = ?, web_url = ?, posted_by = ?,
                        posted_at = ?, safe_error_code = ?
                    WHERE id = ?
                    """,
                    (
                        team_id.strip(), message_id, web_url, posted_by, now,
                        safe_error_code, existing["id"],
                    ),
                )
                pid = existing["id"]
            else:
                conn.execute(
                    """
                    INSERT INTO teams_posts (
                        id, meeting_id, team_id, channel_id, message_id, web_url,
                        posted_by, posted_at, safe_error_code
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid, meeting_id.strip(), team_id.strip(), channel_id.strip(),
                        message_id, web_url, posted_by, now, safe_error_code,
                    ),
                )
        record = self.get_teams_post(meeting_id, channel_id)
        if record is None:
            raise RuntimeError("Failed to save Teams post record")
        return record
