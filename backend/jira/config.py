"""Jira Integration Configuration.

Manages server-side credentials, project allowlists, and team roster mappings.
Strictly defaults allowlisted projects to ['TEST'] to protect graded boards.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from dotenv import load_dotenv

# Default project allowlist: TEST only. Graded boards (PM) are never allowed by default.
DEFAULT_ALLOWLISTED_PROJECTS: List[str] = ["TEST"]

# Default team roster mapping: account IDs are None until explicitly configured.
DEFAULT_ROSTER_MAPPING: Dict[str, Optional[str]] = {
    "Nishi Kasat": None,
    "Dakshya Hegde": None,
    "Rudra Somaiya": None,
    "Arya": None,
}


class ProjectNotAllowlistedError(ValueError):
    """Raised when a Jira write is attempted on a project outside the allowlist."""


class ConfigurationError(ValueError):
    """Raised when required server-side Jira configuration is missing or invalid."""


@dataclass
class JiraConfig:
    jira_url: str = ""
    jira_username: str = ""
    jira_api_token: str = ""
    projects_filter: str = "TEST"
    allowlisted_projects: List[str] = field(default_factory=lambda: list(DEFAULT_ALLOWLISTED_PROJECTS))
    roster_mapping: Dict[str, Optional[str]] = field(default_factory=lambda: dict(DEFAULT_ROSTER_MAPPING))

    @classmethod
    def from_env(cls, env_path: Optional[Path] = None) -> JiraConfig:
        """Load Jira configuration from environment variables or .env file."""
        if env_path and env_path.is_file():
            load_dotenv(env_path)
        else:
            load_dotenv()

        jira_url = os.getenv("JIRA_URL", "").strip().rstrip("/")
        jira_username = os.getenv("JIRA_USERNAME", "").strip()
        jira_api_token = os.getenv("JIRA_API_TOKEN", "").strip()
        projects_filter = os.getenv("JIRA_PROJECTS_FILTER", "TEST").strip().upper()

        # Parse allowlist if provided in environment, otherwise default to TEST
        raw_allowlist = os.getenv("JIRA_ALLOWLISTED_PROJECTS")
        if raw_allowlist:
            allowlisted = [p.strip().upper() for p in raw_allowlist.split(",") if p.strip()]
        else:
            allowlisted = list(DEFAULT_ALLOWLISTED_PROJECTS)

        # Parse roster map if provided as JSON string
        roster_map = dict(DEFAULT_ROSTER_MAPPING)
        raw_roster = os.getenv("JIRA_ROSTER_MAP")
        if raw_roster:
            try:
                parsed_roster = json.loads(raw_roster)
                if isinstance(parsed_roster, dict):
                    roster_map.update(parsed_roster)
            except json.JSONDecodeError:
                pass

        return cls(
            jira_url=jira_url,
            jira_username=jira_username,
            jira_api_token=jira_api_token,
            projects_filter=projects_filter,
            allowlisted_projects=allowlisted,
            roster_mapping=roster_map,
        )

    def is_project_allowed(self, project_key: str) -> bool:
        """Check whether a project key is explicitly permitted for write operations."""
        if not project_key:
            return False
        return project_key.strip().upper() in [p.upper() for p in self.allowlisted_projects]

    def assert_project_allowed(self, project_key: str) -> None:
        """Enforce application-level project write guard. Raises if project is not allowlisted."""
        if not self.is_project_allowed(project_key):
            allowed_str = ", ".join(self.allowlisted_projects)
            raise ProjectNotAllowlistedError(
                f"Write refused: Project '{project_key}' is not on the allowlist ({allowed_str})."
            )

    def validate_credentials(self) -> None:
        """Verify that required credentials are present for live operations."""
        missing = []
        if not self.jira_url:
            missing.append("JIRA_URL")
        if not self.jira_username:
            missing.append("JIRA_USERNAME")
        if not self.jira_api_token:
            missing.append("JIRA_API_TOKEN")

        if missing:
            raise ConfigurationError(
                f"Missing required Jira credentials: {', '.join(missing)}. "
                "Ensure they are set in server-side environment variables or .env."
            )
