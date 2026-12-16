"""Microsoft Teams Workflows Webhook Client (PRD v1.2 §9.3, §11.2, §14).

Handles:
- Webhook URL validation (https only; host ending in .powerplatform.com or .logic.azure.com)
- Exact meeting minutes formatting (both plain text preview and Adaptive Card v1.4)
- Posting Adaptive Card payloads to Microsoft Teams Workflows webhook URLs
- Safe error mapping without ever exposing webhook URLs or secret tokens
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import httpx

ALLOWED_WEBHOOK_HOST_SUFFIXES = (".powerplatform.com", ".logic.azure.com")

_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*$")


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
    def format_minutes(
        title: str,
        meeting_type: str,
        meeting_date: str,
        summary: str,
    ) -> str:
        """Build the exact meeting minutes text preserving the submitted summary."""
        type_label = meeting_type.replace("_", " ").title()
        return (
            f"Meeting: {title}\n"
            f"Type: {type_label}\n"
            f"Date: {meeting_date}\n\n"
            f"{summary}"
        )

    @staticmethod
    def format_adaptive_card(
        title: str,
        meeting_type: str,
        meeting_date: str,
        project_key: str,
        summary: str,
    ) -> Dict[str, Any]:
        """Build the Adaptive Card v1.4 payload for Teams Workflows webhooks (PRD v1.2 §9.3)."""
        type_label = meeting_type.replace("_", " ").title()
        card_summary = _convert_headings_to_bold(summary)
        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": title,
                                "weight": "Bolder",
                                "size": "Large",
                                "wrap": True,
                            },
                            {
                                "type": "FactSet",
                                "facts": [
                                    {"title": "Meeting Type", "value": type_label},
                                    {"title": "Date", "value": meeting_date},
                                    {"title": "Project", "value": project_key},
                                ],
                            },
                            {
                                "type": "TextBlock",
                                "text": card_summary,
                                "wrap": True,
                            },
                        ],
                    },
                }
            ],
        }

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
