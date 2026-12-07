"""Microsoft Teams Graph client (PRD §9.1, §11.2) — Arya A3.

Uses MSAL delegated auth and a mockable HTTP transport so offline tests never
touch live Microsoft Graph.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol
from urllib.parse import urlencode

import httpx


GRAPH_BASE = "https://graph.microsoft.com/v1.0"
DEFAULT_SCOPES = ["ChannelMessage.Send", "Team.ReadBasic.All", "Channel.ReadBasic.All", "offline_access"]


class TeamsClientError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None, safe_code: str = "TEAMS_ERROR"):
        super().__init__(message)
        self.status_code = status_code
        self.safe_code = safe_code


@dataclass
class TokenBundle:
    access_token: str
    refresh_token: Optional[str] = None
    expires_at: Optional[str] = None
    account_label: Optional[str] = None


@dataclass
class HttpResponse:
    status_code: int
    data: Any
    text: str = ""


class HttpTransport(Protocol):
    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Optional[Dict[str, str]] = None,
        json: Any = None,
        data: Any = None,
        params: Optional[Dict[str, str]] = None,
        timeout: float = 30.0,
    ) -> HttpResponse:
        ...


class HttpxTransport:
    """Default live transport. Tests inject a fake instead."""

    def request(self, method, url, *, headers=None, json=None, data=None, params=None, timeout=30.0) -> HttpResponse:
        with httpx.Client(timeout=timeout) as client:
            response = client.request(
                method, url, headers=headers, json=json, data=data, params=params
            )
        try:
            payload = response.json()
        except Exception:
            payload = None
        return HttpResponse(status_code=response.status_code, data=payload, text=response.text)


@dataclass
class TeamsConfig:
    client_id: str
    tenant_id: str
    client_secret: str = ""
    redirect_uri: str = "http://localhost:8000/api/v1/integrations/teams/callback"
    scopes: Optional[List[str]] = None

    @classmethod
    def from_env(cls) -> "TeamsConfig":
        return cls(
            client_id=(os.getenv("MS_CLIENT_ID") or "").strip(),
            tenant_id=(os.getenv("MS_TENANT_ID") or "common").strip() or "common",
            client_secret=(os.getenv("MS_CLIENT_SECRET") or "").strip(),
            redirect_uri=(os.getenv("MS_REDIRECT_URI") or cls.redirect_uri).strip(),
            scopes=DEFAULT_SCOPES.copy(),
        )

    def configured(self) -> bool:
        return bool(self.client_id)


class TeamsGraphClient:
    def __init__(self, config: Optional[TeamsConfig] = None, http: Optional[HttpTransport] = None):
        self.config = config or TeamsConfig.from_env()
        self.http = http or HttpxTransport()

    def authorize_url(self, state: str = "teams") -> str:
        if not self.config.configured():
            raise TeamsClientError("Microsoft Teams is not configured", safe_code="TEAMS_NOT_CONFIGURED")
        query = urlencode({
            "client_id": self.config.client_id,
            "response_type": "code",
            "redirect_uri": self.config.redirect_uri,
            "response_mode": "query",
            "scope": " ".join(self.config.scopes or DEFAULT_SCOPES),
            "state": state,
        })
        return f"https://login.microsoftonline.com/{self.config.tenant_id}/oauth2/v2.0/authorize?{query}"

    def exchange_code(self, code: str) -> TokenBundle:
        """Exchange an auth code for tokens (confidential client when secret is set)."""
        if not self.config.configured():
            raise TeamsClientError("Microsoft Teams is not configured", safe_code="TEAMS_NOT_CONFIGURED")
        data = {
            "client_id": self.config.client_id,
            "scope": " ".join(self.config.scopes or DEFAULT_SCOPES),
            "code": code,
            "redirect_uri": self.config.redirect_uri,
            "grant_type": "authorization_code",
        }
        if self.config.client_secret:
            data["client_secret"] = self.config.client_secret
        return self._token_request(data)

    def refresh(self, refresh_token: str) -> TokenBundle:
        data = {
            "client_id": self.config.client_id,
            "scope": " ".join(self.config.scopes or DEFAULT_SCOPES),
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
        if self.config.client_secret:
            data["client_secret"] = self.config.client_secret
        return self._token_request(data)

    def _token_request(self, form: Dict[str, str]) -> TokenBundle:
        url = f"https://login.microsoftonline.com/{self.config.tenant_id}/oauth2/v2.0/token"
        # Token endpoint expects form body; fake transports may accept json instead.
        response = self.http.request(
            "POST", url,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data=form,
        )
        if response.status_code >= 400:
            raise TeamsClientError("Teams sign-in failed", status_code=response.status_code,
                                  safe_code="TEAMS_AUTH_FAILED")
        payload = response.data or {}
        expires_in = int(payload.get("expires_in") or 0)
        expires_at = None
        if expires_in:
            expires_at = datetime.fromtimestamp(
                datetime.now(timezone.utc).timestamp() + expires_in, tz=timezone.utc
            ).isoformat()
        return TokenBundle(
            access_token=str(payload.get("access_token") or ""),
            refresh_token=payload.get("refresh_token"),
            expires_at=expires_at,
            account_label=None,
        )

    def _graph(self, method: str, path: str, access_token: str, json: Any = None) -> Any:
        response = self.http.request(
            method,
            f"{GRAPH_BASE}{path}",
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
            json=json,
        )
        if response.status_code == 401:
            raise TeamsClientError("Teams token expired or invalid", status_code=401, safe_code="TEAMS_UNAUTHORIZED")
        if response.status_code == 403:
            raise TeamsClientError("Teams permission denied", status_code=403, safe_code="TEAMS_FORBIDDEN")
        if response.status_code == 404:
            raise TeamsClientError("Teams team or channel not found", status_code=404, safe_code="TEAMS_NOT_FOUND")
        if response.status_code >= 400:
            raise TeamsClientError("Teams request failed", status_code=response.status_code, safe_code="TEAMS_ERROR")
        return response.data

    def list_teams(self, access_token: str) -> List[Dict[str, str]]:
        data = self._graph("GET", "/me/joinedTeams", access_token) or {}
        items = data.get("value") if isinstance(data, dict) else data
        out = []
        for item in items or []:
            out.append({"id": str(item.get("id")), "displayName": str(item.get("displayName") or "")})
        return out

    def list_channels(self, access_token: str, team_id: str) -> List[Dict[str, str]]:
        data = self._graph("GET", f"/teams/{team_id}/channels", access_token) or {}
        items = data.get("value") if isinstance(data, dict) else data
        out = []
        for item in items or []:
            out.append({"id": str(item.get("id")), "displayName": str(item.get("displayName") or "")})
        return out

    @staticmethod
    def format_minutes(title: str, meeting_type: str, meeting_date: str, summary: str) -> str:
        """Format unchanged meeting minutes for a channel post."""
        body = (summary or "").strip() or "(no summary)"
        return (
            f"**{title}**\n"
            f"Type: {meeting_type}\n"
            f"Date: {meeting_date}\n\n"
            f"{body}"
        )

    def post_channel_message(
        self, access_token: str, team_id: str, channel_id: str, content: str
    ) -> Dict[str, Optional[str]]:
        payload = {"body": {"contentType": "text", "content": content}}
        data = self._graph(
            "POST",
            f"/teams/{team_id}/channels/{channel_id}/messages",
            access_token,
            json=payload,
        ) or {}
        return {
            "id": str(data.get("id")) if data.get("id") else None,
            "webUrl": data.get("webUrl") or data.get("web_url"),
        }
