"""Jira Integration Package.

Provides MCP client management, configuration, issue service, field mapping,
and enterprise-grade reliability and audit logging mechanisms.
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
    MAX_SEARCH_RESULT_CHARS,
    MAX_TOOL_RESULT_CHARS,
    READ_ONLY_JIRA_TOOLS,
    JiraMcpClient,
    McpToolResult,
)
from backend.jira.pool import (
    JiraMcpSessionPool,
    PooledJiraMcpClient,
    get_jira_mcp_pool,
    get_shared_jira_client,
    reset_jira_mcp_pool,
    shutdown_jira_mcp_pool,
)
from backend.jira.mapper import (
    ActionMappingPlan,
    FieldMappingError,
    JiraFieldMapper,
    MappedToolCall,
)
from backend.jira.logging import (
    AuditLogEntry,
    AuditTimer,
    JiraAuditLogger,
    redact_sensitive_data,
)
from backend.jira.reliability import (
    ERR_ACTION_NOT_APPROVED,
    ERR_AUTHENTICATION_FAILED,
    ERR_INTERNAL_ERROR,
    ERR_INVALID_PAYLOAD,
    ERR_PERMISSION_DENIED,
    ERR_PROJECT_NOT_ALLOWLISTED,
    ERR_RATE_LIMITED,
    ERR_READBACK_FAILED,
    ERR_TIMEOUT,
    ERR_UNAVAILABLE,
    ActionResultStore,
    InMemoryResultStore,
    JiraReliabilityManager,
    RetryPolicy,
    classify_error,
)
from backend.jira.service import (
    JiraActionResult,
    JiraCreateResult,
    JiraIssueService,
)
from backend.jira.snapshot import (
    SnapshotError,
    get_open_tickets,
    normalize_assignee,
    normalize_issue,
)

__all__ = [
    "DEFAULT_ALLOWLISTED_PROJECTS",
    "DEFAULT_ROSTER_MAPPING",
    "ConfigurationError",
    "ProjectNotAllowlistedError",
    "JiraConfig",
    "ENABLED_JIRA_TOOLS",
    "MAX_SEARCH_RESULT_CHARS",
    "MAX_TOOL_RESULT_CHARS",
    "READ_ONLY_JIRA_TOOLS",
    "JiraMcpClient",
    "McpToolResult",
    "JiraMcpSessionPool",
    "PooledJiraMcpClient",
    "get_jira_mcp_pool",
    "get_shared_jira_client",
    "reset_jira_mcp_pool",
    "shutdown_jira_mcp_pool",
    "ActionMappingPlan",
    "FieldMappingError",
    "JiraFieldMapper",
    "MappedToolCall",
    "AuditLogEntry",
    "AuditTimer",
    "JiraAuditLogger",
    "redact_sensitive_data",
    "ERR_ACTION_NOT_APPROVED",
    "ERR_AUTHENTICATION_FAILED",
    "ERR_INTERNAL_ERROR",
    "ERR_INVALID_PAYLOAD",
    "ERR_PERMISSION_DENIED",
    "ERR_PROJECT_NOT_ALLOWLISTED",
    "ERR_RATE_LIMITED",
    "ERR_READBACK_FAILED",
    "ERR_TIMEOUT",
    "ERR_UNAVAILABLE",
    "ActionResultStore",
    "InMemoryResultStore",
    "JiraReliabilityManager",
    "RetryPolicy",
    "classify_error",
    "JiraActionResult",
    "JiraCreateResult",
    "JiraIssueService",
    "SnapshotError",
    "get_open_tickets",
    "normalize_assignee",
    "normalize_issue",
]
