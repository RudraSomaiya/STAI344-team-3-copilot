def generate_mock_plan(transcript: str, tickets: list) -> dict:
    """Fake AI, used when AI_MODE is not 'real'. Needs no model and no keys."""
    sentences = [s.strip() for s in transcript.replace("\n", " ").split(".") if s.strip()]
    if not sentences:
        return {"model": "mock", "actions": []}
    first, last = sentences[0], sentences[-1]

    actions = []
    if tickets:
        ticket = tickets[0]
        target = "In Progress" if ticket["status"] != "In Progress" else "In Review"
        actions.append({"evidence": first, "type": "transition",
                        "issue_key": ticket["key"], "target_status": target})
    actions.append({"evidence": last, "type": "create",
                    "summary": "Follow up on meeting discussion", "assignee": None})
    # Meant to be dropped by the checks: TEST-99 does not exist.
    actions.append({"evidence": first, "type": "update",
                    "issue_key": "TEST-99", "summary": "Rename the old ticket"})
    return {"model": "mock", "actions": actions}
