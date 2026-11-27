from typing import Any, List
from pydantic import BaseModel


class ErrorBody(BaseModel):
    code: str
    message: str
    details: List[Any] = []
    request_id: str


class ErrorResponse(BaseModel):
    """The one error format used by every endpoint (PRD section 9.3)."""
    error: ErrorBody
