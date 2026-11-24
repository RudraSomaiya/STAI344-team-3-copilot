from typing import Optional

# Placeholders taken from the PRD examples.
# Confirm the real values with Daksha / Rudra later.
ROSTER = ["Nishi Kasat", "Dakshya Hegde", "Rudra Somaiya", "Arya"]
ALLOWED_PROJECTS = ["PM"]

# Fake "open tickets" until we read the real ones from Jira.
OPEN_TICKETS = {
    "PM-55": {"status": "To Do", "summary": "Design the Copilot API endpoints"},
    "PM-56": {"status": "In Progress", "summary": "Build the review screen"},
}


def check_action(action, transcript: str) -> Optional[str]:
    """Returns a reason if the action fails a check, otherwise None."""
    if action.issue_key is not None and action.issue_key not in OPEN_TICKETS:
        return f"{action.issue_key} is not an existing open ticket"

    if action.assignee is not None and action.assignee not in ROSTER:
        return f"{action.assignee} is not on the team roster"

    if action.evidence not in transcript:
        return "The evidence quote does not appear in the notes"

    if action.type == "transition":
        current = OPEN_TICKETS[action.issue_key]["status"]
        if current == action.target_status:
            return f"{action.issue_key} is already {current}"

    return None
