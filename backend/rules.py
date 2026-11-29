"""Settings and checks the API shares. Roster and project allowlist come from
Dakshya's Jira config (backend/jira/config.py), so there is one source of truth."""
import difflib
import re
from functools import lru_cache
from typing import Dict, List, Optional

from backend.jira.config import JiraConfig


@lru_cache(maxsize=1)
def get_config() -> JiraConfig:
    return JiraConfig.from_env()


def get_roster() -> List[str]:
    return list(get_config().roster_mapping.keys())


def get_allowed_projects() -> List[str]:
    return list(get_config().allowlisted_projects)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", (text or "").lower())).strip()


def tickets_by_key(tickets: List[dict]) -> Dict[str, dict]:
    return {t["key"]: t for t in tickets}


def resolve_roster_name(name: Optional[str], roster: List[str]) -> Optional[str]:
    """'Nishi' or 'nishi kasat' -> 'Nishi Kasat'. None if the name is not on the roster.

    Rudra's validate_plan and Dakshya's mapper both accept a first name, so we accept it
    too, then store the full roster name so the review screen shows one spelling.
    """
    wanted = " ".join((name or "").lower().split())
    if not wanted:
        return None
    for member in roster:
        if " ".join(member.lower().split()) == wanted:
            return member
    first = [m for m in roster if m.split()[0].lower() == wanted.split()[0]]
    return first[0] if len(first) == 1 else None


def check_action(action, tickets: Dict[str, dict], roster: Optional[List[str]] = None) -> Optional[str]:
    """Backend guard for AI output and for edits. Returns the reason, or None if it passes.

    The evidence quote is checked by Rudra's validate_plan, and it cannot be edited.
    """
    roster = get_roster() if roster is None else roster

    if action.issue_key is not None and action.issue_key not in tickets:
        return f"{action.issue_key} is not an existing open ticket"

    if action.assignee is not None and resolve_roster_name(action.assignee, roster) is None:
        return f"{action.assignee} is not on the team roster"

    if action.type == "transition" and tickets[action.issue_key]["status"] == action.target_status:
        return f"{action.issue_key} is already {action.target_status}"

    if action.type == "create":
        for key, ticket in tickets.items():
            if difflib.SequenceMatcher(None, _clean(ticket["summary"]), _clean(action.summary)).ratio() >= 0.8:
                return f"This looks like a duplicate of {key}"

    return None
