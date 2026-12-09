import logging

from pydantic import ValidationError

from backend import store
from backend.ai_pipeline import AllModelsFailed, analyze
from backend.rules import check_action, get_roster, resolve_roster_name, tickets_by_key
from backend.schemas.action import Action
from backend.tickets import get_open_tickets

logger = logging.getLogger("jira_copilot.processor")


def process_meeting(meeting_id: str) -> None:
    """Runs in the background after POST /meetings (PRD section 5.1, steps 3 to 6).

    A failure marks the meeting failed and writes nothing to Jira. We log only error types
    and model names, never the notes.
    """
    db = store.get_db()
    meeting = db.get_meeting(meeting_id)
    roster = get_roster()

    def fail(message: str) -> None:
        db.update_meeting_status(meeting_id, "failed", error=message)

    try:
        tickets = get_open_tickets(meeting.project_key)
    except Exception as exc:
        logger.error("meeting=%s could not read open tickets: %s", meeting_id, type(exc).__name__)
        fail("Could not read the open tickets from Jira")
        return
    snapshot = tickets_by_key(tickets)
    store.save_snapshot(meeting_id, snapshot)

    try:
        result = analyze(
            transcript=meeting.transcript,
            meeting_date=meeting.meeting_date,
            tickets=tickets,
            roster=roster,
            meeting_type=getattr(meeting, "meeting_type", None) or "standup",
        )
    except AllModelsFailed as exc:
        logger.error("meeting=%s every model failed: %s", meeting_id, exc)
        fail("AI processing failed")
        return
    except Exception as exc:
        logger.error("meeting=%s AI pipeline failed: %s", meeting_id, type(exc).__name__)
        fail("AI processing failed")
        return

    for problem in result["problems"]:
        store.save_problem(db, meeting_id, problem["action"], problem["reason"])

    # AI output is untrusted: every action must satisfy the contract and the checks.
    for raw in result["actions"]:
        try:
            action = Action(**raw)
        except ValidationError as e:
            store.save_problem(db, meeting_id, raw, "; ".join(err["msg"] for err in e.errors()))
            continue

        reason = check_action(action, snapshot, roster)
        if reason:
            store.save_problem(db, meeting_id, raw, reason)
            continue
        if action.assignee:
            action.assignee = resolve_roster_name(action.assignee, roster)  # 'Nishi' -> 'Nishi Kasat'

        db.create_action(meeting_id, **{n: getattr(action, n) for n in store.ACTION_FIELDS},
                         state="pending")

    db.update_meeting_status(meeting_id, "ready", model=result["model"])
