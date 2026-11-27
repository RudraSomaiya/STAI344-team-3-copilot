def generate_mock_plan(transcript: str) -> dict:
    """Fake AI. Replaced by Rudra's core/actions.py in the AI pipeline ticket."""
    sentences = [s.strip() for s in transcript.replace("\n", " ").split(".") if s.strip()]
    if not sentences:
        return {"model": "mock", "actions": []}
    first, last = sentences[0], sentences[-1]

    return {
        "model": "mock",
        "actions": [
            {"evidence": first, "type": "transition",
             "issue_key": "TEST-1", "target_status": "In Progress"},
            {"evidence": last, "type": "create",
             "summary": "Follow up on meeting discussion", "assignee": None},
            # Meant to be dropped by the checks: TEST-99 does not exist.
            {"evidence": first, "type": "update",
             "issue_key": "TEST-99", "summary": "Rename the old ticket"},
        ],
    }
