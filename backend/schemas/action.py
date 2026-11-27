from typing import Optional, Literal
from pydantic import BaseModel, model_validator

ActionType = Literal["create", "update", "transition", "flag_blocker"]
Status = Literal["To Do", "In Progress", "In Review", "Done"]
ActionState = Literal["pending", "approved", "rejected", "applied", "failed"]


class Action(BaseModel):
    """One proposed Jira change (PRD section 7.1). No priority or due date: out of scope."""
    evidence: str
    type: ActionType
    issue_key: Optional[str] = None
    summary: Optional[str] = None
    description: Optional[str] = None
    assignee: Optional[str] = None
    target_status: Optional[Status] = None
    blocker: Optional[str] = None

    @model_validator(mode="after")
    def check_required_fields(self):
        if not self.evidence.strip():
            raise ValueError("evidence is required")
        if self.type == "create":
            if self.issue_key:
                raise ValueError("a create action must not have an issue_key")
            if not self.summary:
                raise ValueError("summary is required for a create action")
            if len(self.summary.split()) > 12:
                raise ValueError("summary must be at most 12 words")
        else:
            if not self.issue_key:
                raise ValueError("issue_key is required for this action type")
        if self.type == "update" and not (self.summary or self.description or self.assignee):
            raise ValueError("an update needs at least one changed field")
        if self.type == "transition" and not self.target_status:
            raise ValueError("target_status is required for a transition")
        if self.type == "flag_blocker" and not self.blocker:
            raise ValueError("blocker is required for a flag_blocker action")
        return self


class ActionEdit(BaseModel):
    """Fields a reviewer may change before approval. Send only what changes."""
    issue_key: Optional[str] = None
    summary: Optional[str] = None
    description: Optional[str] = None
    assignee: Optional[str] = None
    target_status: Optional[Status] = None
    blocker: Optional[str] = None


class ActionResponse(BaseModel):
    id: int
    meeting_id: int
    state: ActionState
    evidence: str
    type: ActionType
    issue_key: Optional[str] = None
    summary: Optional[str] = None
    description: Optional[str] = None
    assignee: Optional[str] = None
    target_status: Optional[Status] = None
    blocker: Optional[str] = None


class ActionOutcome(BaseModel):
    message: str
    action: ActionResponse
