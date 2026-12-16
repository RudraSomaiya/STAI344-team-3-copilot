from typing import List
from fastapi import APIRouter, HTTPException

from backend.rules import get_allowed_projects, get_roster

router = APIRouter(tags=["projects"])


@router.get("/projects", response_model=List[str])
def list_projects():
    """Projects the user may choose (the allowlist from the Jira config)."""
    return get_allowed_projects()


@router.get("/projects/{project_key}/roster", response_model=List[str])
def get_project_roster(project_key: str):
    """Return the constrained team roster for an allowlisted Jira project."""
    clean_key = project_key.strip().upper()
    if clean_key not in get_allowed_projects():
        raise HTTPException(
            404,
            detail={
                "code": "PROJECT_NOT_FOUND",
                "message": f"Project '{clean_key}' is not in the allowlist.",
            },
        )
    return get_roster()
