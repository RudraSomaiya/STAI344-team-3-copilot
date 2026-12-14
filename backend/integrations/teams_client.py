"""Microsoft Teams Graph client (PRD §9.1, §11.2).

Uses OAuth2 auth-code flow (confidential client when secret is set) and a mockable
HTTP transport so offline tests never touch live Microsoft Graph.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol
from urllib.parse import urlencode

import httpx


GRAPH_BASE = "https://graph.microsoft.com/v1.0"
DEFAULT_SCOPES = [
    "ChannelMessage.Send",
    "Team.ReadBasic.All",
    "Channel.ReadBasic.All",
    "User.Read",
    "offline_access",
]


class TeamsClientError(Exception):
    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        safe_code: str = "TEAMS_ERROR",
    ):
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

    def request(
        self, method, url, *, headers=None, json=None, data=None, params=None, timeout=30.0
    ) -> HttpResponse:
        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.request(
                    method, url, headers=headers, json=json, data=data, params=params
                )
        except httpx.TimeoutException as exc:
            raise TeamsClientError(
                "Teams request timed out", status_code=504, safe_code="TEAMS_TIMEOUT"
            ) from exc
        except httpx.HTTPError as exc:
            raise TeamsClientError(
                "Teams request failed", status_code=502, safe_code="TEAMS_ERROR"
            ) from exc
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
            redirect_uri=(
                os.getenv("MS_REDIRECT_URI") or cls.redirect_uri
            ).strip(),
            scopes=DEFAULT_SCOPES.copy(),
        )

    def configured(self) -> bool:
        return bool(self.client_id)


class TeamsGraphClient:
    def __init__(
        self, config: Optional[TeamsConfig] = None, http: Optional[HttpTransport] = None
    ):
        self.config = config or TeamsConfig.from_env()
        self.http = http or HttpxTransport()

    def authorize_url(self, state: str) -> str:
        if not self.config.configured():
            raise TeamsClientError(
                "Microsoft Teams is not configured", safe_code="TEAMS_NOT_CONFIGURED"
            )
        if not (state or "").strip():
            raise TeamsClientError("OAuth state is required", safe_code="TEAMS_AUTH_FAILED")
        query = urlencode({
            "client_id": self.config.client_id,
            "response_type": "code",
            "redirect_uri": self.config.redirect_uri,
            "response_mode": "query",
            "scope": " ".join(self.config.scopes or DEFAULT_SCOPES),
            "state": state,
        })
        return (
            f"https://login.microsoftonline.com/{self.config.tenant_id}"
            f"/oauth2/v2.0/authorize?{query}"
        )

    def exchange_code(self, code: str) -> TokenBundle:
        if not self.config.configured():
            raise TeamsClientError(
                "Microsoft Teams is not configured", safe_code="TEAMS_NOT_CONFIGURED"
            )
        data = {
            "client_id": self.config.client_id,
            "scope": " ".join(self.config.scopes or DEFAULT_SCOPES),
            "code": code,
            "redirect_uri": self.config.redirect_uri,
            "grant_type": "authorization_code",
        }
        if self.config.client_secret:
            data["client_secret"] = self.config.client_secret
        bundle = self._token_request(data)
        bundle.account_label = self.fetch_account_label(bundle.access_token)
        return bundle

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
        url = (
            f"https://login.microsoftonline.com/{self.config.tenant_id}"
            "/oauth2/v2.0/token"
        )
        response = self.http.request(
            "POST",
            url,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data=form,
        )
        if response.status_code >= 400:
            raise TeamsClientError(
                "Teams sign-in failed",
                status_code=response.status_code,
                safe_code="TEAMS_AUTH_FAILED",
            )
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

    def fetch_account_label(self, access_token: str) -> Optional[str]:
        """Populate connected_account from Graph /me (UPN or displayName)."""
        try:
            data = self._graph("GET", "/me", access_token) or {}
        except TeamsClientError:
            return None
        return (
            (data.get("userPrincipalName") or data.get("mail") or data.get("displayName") or "")
            .strip()
            or None
        )

    def _graph(self, method: str, path: str, access_token: str, json: Any = None) -> Any:
        response = self.http.request(
            method,
            f"{GRAPH_BASE}{path}",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json=json,
        )
        if response.status_code == 401:
            raise TeamsClientError(
                "Teams token expired or invalid",
                status_code=401,
                safe_code="TEAMS_UNAUTHORIZED",
            )
        if response.status_code == 403:
            raise TeamsClientError(
                "Teams permission denied",
                status_code=403,
                safe_code="TEAMS_FORBIDDEN",
            )
        if response.status_code == 404:
            raise TeamsClientError(
                "Teams team or channel not found",
                status_code=404,
                safe_code="TEAMS_NOT_FOUND",
            )
        if response.status_code >= 400:
            raise TeamsClientError(
                "Teams request failed",
                status_code=response.status_code,
                safe_code="TEAMS_ERROR",
            )
        return response.data

    def list_teams(self, access_token: str) -> List[Dict[str, str]]:
        data = self._graph("GET", "/me/joinedTeams", access_token) or {}
        items = data.get("value") if isinstance(data, dict) else data
        out = []
        for item in items or []:
            out.append({
                "id": str(item.get("id")),
                "display_name": str(item.get("displayName") or item.get("display_name") or ""),
            })
        return out

    def list_channels(self, access_token: str, team_id: str) -> List[Dict[str, str]]:
        data = self._graph("GET", f"/teams/{team_id}/channels", access_token) or {}
        items = data.get("value") if isinstance(data, dict) else data
        out = []
        for item in items or []:
            out.append({
                "id": str(item.get("id")),
                "display_name": str(item.get("displayName") or item.get("display_name") or ""),
            })
        return out

    @staticmethod
    def format_minutes(title: str, meeting_type: str, meeting_date: str, summary: str) -> str:
        """Format meeting minutes for a channel post. summary is the unchanged notes text."""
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
