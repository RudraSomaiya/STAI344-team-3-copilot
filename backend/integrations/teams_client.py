"""Microsoft Teams Workflows Webhook Client (PRD v1.2 §9.3, §11.2, §14).

Handles:
- Webhook URL validation (https only; host ending in .powerplatform.com or .logic.azure.com)
- Exact meeting minutes formatting: the Adaptive Card v1.4 and its plain-text preview
  come from one builder, with a size guard under the Teams message limit
- Posting Adaptive Card payloads to Microsoft Teams Workflows webhook URLs
- Safe error mapping without ever exposing webhook URLs or secret tokens
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx

# httpx logs every request URL at INFO. A webhook URL carries its secret signature
# (sig=...), so keep these loggers quiet even when the app runs with INFO logging.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

ALLOWED_WEBHOOK_HOST_SUFFIXES = (".powerplatform.com", ".logic.azure.com")

# Teams rejects or silently drops messages over about 28 KB; keep a safety margin.
MAX_CARD_PAYLOAD_BYTES = 26_000
SHORTENED_NOTE = "(Shortened to fit Teams. Full notes are in Wispr Flow / Jira Copilot.)"

_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*$")


def _json_size(value: Any) -> int:
    """Encoded size in bytes. ensure_ascii=True is the larger of httpx's encodings."""
    return len(json.dumps(value, ensure_ascii=True).encode("utf-8"))


def fit_summary(summary: str, budget_bytes: int) -> str:
    """Return summary unchanged if its JSON form fits budget_bytes, else shorten it.

    Cuts at a line break where one is close, and ends with SHORTENED_NOTE.
    """
    if _json_size(summary) <= budget_bytes:
        return summary
    tail = "\n\n" + SHORTENED_NOTE
    lo, hi = 0, len(summary)
    while lo < hi:  # longest prefix whose shortened form fits
        mid = (lo + hi + 1) // 2
        if _json_size(summary[:mid].rstrip() + tail) <= budget_bytes:
            lo = mid
        else:
            hi = mid - 1
    cut = summary[:lo]
    newline = cut.rfind("\n")
    if newline > lo * 0.8:
        cut = cut[:newline]
    return cut.rstrip() + tail


class TeamsClientError(Exception):
    """Typed safe error for Teams Workflows webhook operations."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 502,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def validate_webhook_url(webhook_url: str) -> str:
    """Validate that a Teams Workflows webhook URL uses HTTPS and an allowed host suffix.

    Allowed hosts: *.powerplatform.com or *.logic.azure.com.
    Raises TeamsClientError(code='INVALID_WEBHOOK_URL', status_code=400) if invalid.
    """
    raw = (webhook_url or "").strip()
    if not raw:
        raise TeamsClientError(
            "INVALID_WEBHOOK_URL",
            "Webhook URL is required.",
            status_code=400,
        )

    parsed = urlparse(raw)
    if parsed.scheme.lower() != "https":
        raise TeamsClientError(
            "INVALID_WEBHOOK_URL",
            "Teams webhook URL must use HTTPS.",
            status_code=400,
        )

    host = (parsed.hostname or "").lower()
    if not host or not any(host.endswith(suffix) for suffix in ALLOWED_WEBHOOK_HOST_SUFFIXES):
        raise TeamsClientError(
            "INVALID_WEBHOOK_URL",
            "Teams webhook URL host must end with .powerplatform.com or .logic.azure.com.",
            status_code=400,
        )

    return raw


def _convert_headings_to_bold(text: str) -> str:
    """Convert Markdown # heading lines to **heading** for Adaptive Card TextBlock compatibility."""
    lines = text.splitlines()
    converted = []
    for line in lines:
        match = _HEADING_RE.match(line)
        if match:
            converted.append(f"**{match.group(1)}**")
        else:
            converted.append(line)
    return "\n".join(converted)


class TeamsClient:
    """Client for posting meeting minutes to Microsoft Teams via Workflows webhooks."""

    def __init__(self, timeout: float = 15.0) -> None:
        self.timeout = timeout

    @staticmethod
    def _card(title: str, facts: List[Tuple[str, str]], text: str) -> Dict[str, Any]:
        """Wrap one Adaptive Card v1.4 in the message envelope Workflows expects."""
        body: List[Dict[str, Any]] = [
            {"type": "TextBlock", "text": title, "weight": "Bolder", "size": "Large", "wrap": True},
        ]
        if facts:
            body.append({
                "type": "FactSet",
                "facts": [{"title": k, "value": v} for k, v in facts],
            })
        body.append({"type": "TextBlock", "text": text, "wrap": True})
        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": body,
                    },
                }
            ],
        }

    @classmethod
    def build_minutes(
        cls,
        title: str,
        meeting_type: str,
        meeting_date: str,
        project_key: str,
        summary: str,
    ) -> Tuple[Dict[str, Any], str]:
        """Build the card to post and its exact plain-text preview from the same parts.

        The summary is unchanged except that heading lines become bold (cards do not
        render headings) and, if the card would exceed MAX_CARD_PAYLOAD_BYTES, it is
        shortened with SHORTENED_NOTE at the end.
        """
        type_label = meeting_type.replace("_", " ").title()
        facts = [("Meeting Type", type_label), ("Date", meeting_date), ("Project", project_key)]
        text = _convert_headings_to_bold(summary)
        card = cls._card(title, facts, text)
        size = _json_size(card)
        if size > MAX_CARD_PAYLOAD_BYTES:
            overhead = size - _json_size(text)
            text = fit_summary(text, MAX_CARD_PAYLOAD_BYTES - overhead)
            card = cls._card(title, facts, text)
        preview = "\n".join([title] + [f"{k}: {v}" for k, v in facts]) + "\n\n" + text
        return card, preview

    @classmethod
    def format_adaptive_card(
        cls,
        title: str,
        meeting_type: str,
        meeting_date: str,
        project_key: str,
        summary: str,
    ) -> Dict[str, Any]:
        """Adaptive Card v1.4 payload for Teams Workflows webhooks (PRD v1.2 §11.2)."""
        return cls.build_minutes(title, meeting_type, meeting_date, project_key, summary)[0]

    @classmethod
    def format_preview(
        cls,
        title: str,
        meeting_type: str,
        meeting_date: str,
        project_key: str,
        summary: str,
    ) -> str:
        """The exact text the card shows: title, fact lines, then the summary."""
        return cls.build_minutes(title, meeting_type, meeting_date, project_key, summary)[1]

    @classmethod
    def format_test_card(cls, team_name: str, channel_name: str) -> Dict[str, Any]:
        """Small card used by the Send test button and the smoke script."""
        return cls._card(
            "[TEST] Jira Copilot connection check",
            [("Team", team_name), ("Channel", channel_name)],
            "Jira Copilot can post to this channel. You can ignore or delete this message.",
        )

    def post_webhook_card(
        self,
        webhook_url: str,
        card_payload: Dict[str, Any],
    ) -> Dict[str, Optional[str]]:
        """Post an Adaptive Card payload to a Teams Workflows webhook URL.

        Returns {"message_id": <x-ms-workflow-run-id or None>, "web_url": None}.
        Raises TeamsClientError on timeout (TEAMS_TIMEOUT, 504) or HTTP failure (502).
        """
        validate_webhook_url(webhook_url)

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    webhook_url,
                    json=card_payload,
                    headers={"Content-Type": "application/json"},
                )
        except httpx.TimeoutException as exc:
            raise TeamsClientError(
                "TEAMS_TIMEOUT",
                "Timed out waiting for Microsoft Teams webhook response. Please check the channel before retrying.",
                status_code=504,
            ) from exc
        except httpx.RequestError as exc:
            raise TeamsClientError(
                "TEAMS_POST_FAILED",
                "Unable to reach the Microsoft Teams webhook endpoint.",
                status_code=502,
            ) from exc

        if resp.status_code not in (200, 201, 202, 204):
            if resp.status_code in (404, 410):
                raise TeamsClientError(
                    "TEAMS_WEBHOOK_NOT_FOUND",
                    "The configured Teams webhook URL is no longer valid or has been deleted.",
                    status_code=404,
                )
            if resp.status_code in (401, 403):
                raise TeamsClientError(
                    "TEAMS_PERMISSION_DENIED",
                    "The Teams webhook rejected the request. Check that the Workflow is enabled.",
                    status_code=403,
                )
            if resp.status_code in (400, 413):
                raise TeamsClientError(
                    "TEAMS_CARD_REJECTED",
                    "Teams refused the message format. Copy minutes still works.",
                    status_code=502,
                )
            if resp.status_code == 429:
                headers = resp.headers or {}
                retry_after = headers.get("retry-after") or headers.get("Retry-After")
                raise TeamsClientError(
                    "TEAMS_RATE_LIMITED",
                    "Teams is limiting requests right now. Try again shortly.",
                    status_code=429,
                    details={"retry_after": retry_after} if retry_after else None,
                )
            raise TeamsClientError(
                "TEAMS_POST_FAILED",
                f"Microsoft Teams webhook returned HTTP {resp.status_code}.",
                status_code=502,
            )

        run_id = resp.headers.get("x-ms-workflow-run-id") or resp.headers.get("X-Ms-Workflow-Run-Id")
        return {
            "message_id": run_id,
            "web_url": None,
        }
