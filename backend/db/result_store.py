"""SQLite-backed ActionResultStore for Jira Idempotency (PM-122, PRD §9.4 & §9.5).

Implements the pluggable ActionResultStore protocol defined in backend.jira.reliability,
persisting action execution outcomes into SQLite to guarantee that:
1. Replaying an already-applied action returns the stored result with 0 Jira API calls.
2. Idempotency guarantees survive complete application restarts.
3. Both production workflows and standalone service tests run reliably.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from backend.db.connection import get_db_connection, init_db
from backend.db.models import ResultRecord
from backend.db.repository import DarnDatabase
from backend.jira.reliability import ActionResultStore
from backend.jira.service import JiraActionResult


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SqliteActionResultStore:
    """
    SQLite implementation of the ActionResultStore protocol.
    Guarantees durable, restart-safe idempotency for Jira actions.
    """

    def __init__(
        self,
        db: Optional[DarnDatabase] = None,
        db_path: Optional[Union[str, Path]] = None,
    ) -> None:
        self.db = db or DarnDatabase(db_path=db_path)
        self.db_path = self.db.db_path
        # Ensure schema tables exist
        init_db(self.db_path)

    def _ensure_action_exists(self, conn, action_id: str, action_type: str = "create") -> None:
        """
        Helper ensuring an action record exists before inserting into results,
        satisfying the foreign key constraint during standalone service testing.
        """
        cur = conn.execute("SELECT 1 FROM actions WHERE id = ?", (action_id,))
        if cur.fetchone() is not None:
            return

        # Ensure a default meeting exists
        default_meeting_id = "meet_standalone_system"
        conn.execute(
            """
            INSERT OR IGNORE INTO meetings (
                id, title, meeting_date, project_key, transcript, status, created_at
            )
            VALUES (?, 'Standalone Service Session', ?, 'TEST', '(Direct execution)', 'ready', ?)
            """,
            (default_meeting_id, _utcnow_iso()[:10], _utcnow_iso()),
        )

        # Insert stub action
        now = _utcnow_iso()
        conn.execute(
            """
            INSERT OR IGNORE INTO actions (
                id, meeting_id, evidence, type, state, created_at, updated_at
            )
            VALUES (?, ?, '(Direct API invocation)', ?, 'applied', ?, ?)
            """,
            (action_id, default_meeting_id, action_type, now, now),
        )

    async def get_result(self, action_id: str) -> Optional[JiraActionResult]:
        """
        Retrieve a stored result for an action_id (implements ActionResultStore).
        Reconstructs a JiraActionResult object matching the original execution outcome.
        """
        if not action_id:
            return None

        clean_id = action_id.strip()
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM results WHERE action_id = ?", (clean_id,))
            row = cursor.fetchone()
            if row is None:
                return None

        # Reconstruct JiraActionResult
        raw_details = row["details"]
        details_dict: Dict[str, Any] = {}
        if raw_details:
            try:
                details_dict = json.loads(raw_details)
            except json.JSONDecodeError:
                details_dict = {"raw": raw_details}

        action_type = details_dict.get("action_type", "create")
        verified_readback = bool(details_dict.get("verified_readback", True))
        error_msg = details_dict.get("error", row["safe_error_code"])

        return JiraActionResult(
            outcome=row["outcome"],
            action_type=action_type,
            jira_key=row["jira_key"],
            jira_url=row["jira_url"],
            verified_readback=verified_readback,
            error=error_msg,
            action_id=clean_id,
            details=details_dict,
            applied_at=row["applied_at"],
        )

    async def save_result(self, action_id: str, result: Any) -> None:
        """
        Persist an execution result into SQLite (implements ActionResultStore).
        """
        if not action_id:
            return

        clean_id = action_id.strip()
        outcome = getattr(result, "outcome", None) or (
            result.get("outcome") if isinstance(result, dict) else "success"
        )
        jira_key = getattr(result, "jira_key", None) or (
            result.get("jira_key") if isinstance(result, dict) else None
        )
        jira_url = getattr(result, "jira_url", None) or (
            result.get("jira_url") if isinstance(result, dict) else None
        )
        safe_error_code = (
            getattr(result, "safe_error_code", None)
            or getattr(result, "error", None)
            or (result.get("safe_error_code") if isinstance(result, dict) else None)
        )
        applied_at = getattr(result, "applied_at", None) or (
            result.get("applied_at") if isinstance(result, dict) else _utcnow_iso()
        )
        if not applied_at:
            applied_at = _utcnow_iso()

        # Build details payload
        action_type = getattr(result, "action_type", None) or (
            result.get("action_type") if isinstance(result, dict) else "create"
        )
        verified_readback = getattr(result, "verified_readback", None)
        if verified_readback is None and isinstance(result, dict):
            verified_readback = result.get("verified_readback", True)

        details_dict: Dict[str, Any] = {
            "action_type": action_type,
            "verified_readback": bool(verified_readback if verified_readback is not None else True),
            "error": getattr(result, "error", None) or (result.get("error") if isinstance(result, dict) else None),
        }

        # Merge existing details if present
        existing_details = getattr(result, "details", None) or (
            result.get("details") if isinstance(result, dict) else None
        )
        if isinstance(existing_details, dict):
            details_dict.update(existing_details)

        with get_db_connection(self.db_path) as conn:
            # Satisfy foreign key constraint if action doesn't exist yet
            self._ensure_action_exists(conn, clean_id, action_type=action_type)

            # Insert or replace into results
            conn.execute(
                """
                INSERT OR REPLACE INTO results (
                    action_id, outcome, jira_key, jira_url, safe_error_code, applied_at, details
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_id,
                    outcome,
                    jira_key.strip().upper() if jira_key else None,
                    jira_url,
                    safe_error_code,
                    applied_at,
                    json.dumps(details_dict),
                ),
            )

            # Synchronize action terminal state
            terminal_state = "applied" if outcome == "success" else "failed"
            conn.execute(
                "UPDATE actions SET state = ?, updated_at = ? WHERE id = ?",
                (terminal_state, applied_at, clean_id),
            )

    async def clear(self) -> None:
        """Clear all stored results (primarily for test resets)."""
        with get_db_connection(self.db_path) as conn:
            conn.execute("DELETE FROM results")

    async def list_all(self) -> List[ResultRecord]:
        """Fetch all stored ResultRecord entries."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM results ORDER BY applied_at DESC")
            return [ResultRecord.from_row(row) for row in cursor.fetchall()]
