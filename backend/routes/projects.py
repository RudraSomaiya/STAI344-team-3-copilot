from typing import List
from fastapi import APIRouter

from backend.rules import ALLOWED_PROJECTS

router = APIRouter(tags=["projects"])


@router.get("/projects", response_model=List[str])
def list_projects():
    """Projects the user may choose (the configured allowlist)."""
    return ALLOWED_PROJECTS
