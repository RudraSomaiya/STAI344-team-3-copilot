from typing import Optional

# Temporary values. Later they come from Dakshya's Jira config and open-ticket fetcher.
ROSTER = ["Nishi Kasat", "Dakshya Hegde", "Rudra Somaiya", "Arya"]
ALLOWED_PROJECTS = ["TEST"]  # Copilot writes only to the TEST project (PRD section 9.4)

OPEN_TICKETS = {
    "TEST-1": {"status": "To Do", "summary": "Design the Copilot API endpoints"},
    "TEST-2": {"status": "In Progress", "summary": "Build the review screen"},
}


def _clean(text: str) -> str:
    return " ".join(text.split()).lower()


def check_action(action, transcript: str) -> Optional[str]:
    """Returns the reason an action fails a check, or None if it passes."""
    if action.issue_key is not None and action.issue_key not in OPEN_TICKETS:
        return f"{action.issue_key} is not an existing open ticket"

    if action.assignee is not None and action.assignee not in ROSTER:
        return f"{action.assignee} is not on the team roster"

    if _clean(action.evidence) not in _clean(transcript):
        return "The evidence quote does not appear in the notes"

    if action.type == "transition":
        current = OPEN_TICKETS[action.issue_key]["status"]
        if current == action.target_status:
            return f"{action.issue_key} is already {current}"

    if action.type == "create":
        for key, ticket in OPEN_TICKETS.items():
            if _clean(ticket["summary"]) == _clean(action.summary):
                return f"This looks like a duplicate of {key}"

    return None
