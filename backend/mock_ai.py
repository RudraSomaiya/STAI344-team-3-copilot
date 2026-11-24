def generate_mock_plan(transcript: str) -> dict:
    """Fake AI. Replace with Rudra's real module later."""
    sentences = [s.strip() for s in transcript.replace("\n", " ").split(".") if s.strip()]
    first = sentences[0]
    last = sentences[-1]

    return {
        "model": "mock",
        "actions": [
            {"evidence": first, "type": "transition",
             "issue_key": "PM-55", "target_status": "In Progress"},
            {"evidence": last, "type": "create",
             "summary": "Follow up on meeting discussion", "assignee": None},
            # This one is meant to be dropped: PM-10 does not exist.
            {"evidence": first, "type": "update",
             "issue_key": "PM-10", "summary": "Rename the old ticket"},
        ],
    }