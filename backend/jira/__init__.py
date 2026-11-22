"""Jira Integration Package.

Provides MCP client management, configuration, issue service, and reliability mechanisms.
"""

from backend.jira.config import (
    DEFAULT_ALLOWLISTED_PROJECTS,
    DEFAULT_ROSTER_MAPPING,
    ConfigurationError,
    JiraConfig,
    ProjectNotAllowlistedError,
)
from backend.jira.client import (
    ENABLED_JIRA_TOOLS,
    JiraMcpClient,
    McpToolResult,
)
from backend.jira.service import (
    JiraCreateResult,
    JiraIssueService,
)

__all__ = [
    "DEFAULT_ALLOWLISTED_PROJECTS",
    "DEFAULT_ROSTER_MAPPING",
    "ConfigurationError",
    "ProjectNotAllowlistedError",
    "JiraConfig",
    "ENABLED_JIRA_TOOLS",
    "JiraMcpClient",
    "McpToolResult",
    "JiraCreateResult",
    "JiraIssueService",
]
