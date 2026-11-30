from typing import List
from fastapi import APIRouter

from backend.rules import get_allowed_projects

router = APIRouter(tags=["projects"])


@router.get("/projects", response_model=List[str])
def list_projects():
    """Projects the user may choose (the allowlist from the Jira config)."""
    return get_allowed_projects()
