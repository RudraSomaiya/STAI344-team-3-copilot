"""Pydantic Schemas for Execution Route (PRD §7.1 & §9.3).

Defines request/response contracts for POST /api/v1/meetings/{id}/apply
and the unified error format.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Standard unified error envelope required by PRD §9.3."""
    code: str = Field(..., description="Machine-readable error code (e.g. ERR_NOT_FOUND, ACTION_NOT_APPROVED)")
    message: str = Field(..., description="Human-readable explanation")
    details: Optional[List[Any]] = Field(default_factory=list, description="Additional context or validation details")
    request_id: Optional[str] = Field(default=None, description="Tracking request identifier")


class ErrorResponse(BaseModel):
    """Unified error response object."""
    error: ErrorDetail


class ActionResultItem(BaseModel):
    """Per-action result detail returned by POST /api/v1/meetings/{id}/apply."""
    action_id: str = Field(..., description="Action ID from SQLite persistence")
    action_type: str = Field(..., description="Action type: create, update, transition, flag_blocker")
    outcome: str = Field(..., description="'success' or 'failed'")
    jira_key: Optional[str] = Field(default=None, description="Created or modified Jira ticket key (e.g. TEST-101)")
    jira_url: Optional[str] = Field(default=None, description="Direct URL to issue in Jira Cloud")
    verified_readback: bool = Field(default=False, description="Whether state was verified via read-back inspection")
    error: Optional[str] = Field(default=None, description="Error message if execution failed")
    safe_error_code: Optional[str] = Field(default=None, description="Safe categorized error code")
    applied_at: Optional[str] = Field(default=None, description="ISO-8601 timestamp of execution")


class ApplyResponse(BaseModel):
    """Response returned upon applying approved actions for a meeting."""
    meeting_id: str = Field(..., description="Meeting ID")
    project_key: str = Field(..., description="Target Jira project key")
    total_approved: int = Field(..., description="Total approved actions submitted for execution")
    applied_count: int = Field(..., description="Count of successfully applied actions")
    failed_count: int = Field(..., description="Count of actions that failed execution")
    results: List[ActionResultItem] = Field(default_factory=list, description="Per-action execution outcomes")
