from typing import Literal, Optional
from pydantic import BaseModel


class ApplyResult(BaseModel):
    """What happened when one approved action was applied to Jira (PRD section 9.5)."""
    action_id: int
    outcome: Literal["success", "failed"]
    jira_key: Optional[str] = None
    jira_url: Optional[str] = None
    error_code: Optional[str] = None
    message: Optional[str] = None
