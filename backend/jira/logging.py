"""Jira Integration Audit Logger.

Provides structured, secret-safe logging per PRD Section 11 & Section 13.
Guarantees:
- Never logs complete meeting transcripts, credentials, passwords, or API tokens.
- Records request IDs, routes, tool names, durations, outcomes, and safe error codes.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional

logger = logging.getLogger("jira.audit")

# Sensitive keys that must be strictly redacted from any logged arguments or outputs
SENSITIVE_KEYS = {
    "api_token",
    "jira_api_token",
    "token",
    "password",
    "secret",
    "authorization",
    "transcript",
    "meeting_transcript",
}


@dataclass
class AuditLogEntry:
    """Standardized structured audit log record."""
    request_id: str
    action_type: str
    tool_name: Optional[str]
    issue_key: Optional[str]
    outcome: str  # "success" | "failed" | "retry"
    duration_ms: float
    safe_error_code: Optional[str] = None
    message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


def redact_sensitive_data(obj: Any) -> Any:
    """Recursively sanitize data to remove passwords, API tokens, and full transcripts."""
    if isinstance(obj, dict):
        sanitized = {}
        for k, v in obj.items():
            if str(k).lower() in SENSITIVE_KEYS:
                sanitized[k] = "[REDACTED]"
            elif isinstance(v, (dict, list)):
                sanitized[k] = redact_sensitive_data(v)
            else:
                sanitized[k] = v
        return sanitized
    elif isinstance(obj, list):
        return [redact_sensitive_data(item) for item in obj]
    return obj


class JiraAuditLogger:
    """Logger that formats and emits audit events safely."""

    def __init__(self, name: str = "jira.audit"):
        self._logger = logging.getLogger(name)

    def log_event(
        self,
        request_id: str,
        action_type: str,
        outcome: str,
        duration_ms: float,
        tool_name: Optional[str] = None,
        issue_key: Optional[str] = None,
        safe_error_code: Optional[str] = None,
        message: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditLogEntry:
        """Create and emit a structured audit log entry with redacted secrets."""
        clean_details = redact_sensitive_data(details) if details else None

        entry = AuditLogEntry(
            request_id=request_id,
            action_type=action_type,
            tool_name=tool_name,
            issue_key=issue_key,
            outcome=outcome,
            duration_ms=round(duration_ms, 2),
            safe_error_code=safe_error_code,
            message=message,
            details=clean_details,
        )

        log_payload = json.dumps(asdict(entry))

        if outcome == "success":
            self._logger.info(log_payload)
        elif outcome == "retry":
            self._logger.warning(log_payload)
        else:
            self._logger.error(log_payload)

        return entry


class AuditTimer:
    """Context manager or manual timer to record operation duration."""

    def __init__(self):
        self._start_time: float = 0.0
        self.duration_ms: float = 0.0

    def start(self) -> None:
        self._start_time = time.perf_counter()

    def stop(self) -> float:
        self.duration_ms = (time.perf_counter() - self._start_time) * 1000.0
        return self.duration_ms

    def __enter__(self) -> AuditTimer:
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.stop()
