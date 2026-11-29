import logging

from pydantic import ValidationError

from backend import store
from backend.ai_pipeline import AllModelsFailed, analyze
from backend.rules import check_action, get_roster, resolve_roster_name, tickets_by_key
from backend.schemas.action import Action
from backend.tickets import get_open_tickets

logger = logging.getLogger("jira_copilot.processor")


def _fail(record: dict, message: str) -> None:
    record["status"] = "failed"
    record["error"] = message


def process_meeting(meeting_id: int) -> None:
    """Runs in the background after POST /meetings (PRD section 5.1, steps 3 to 6).

    A failure marks the meeting failed and writes nothing to Jira. We log only error types
    and model names, never the notes.
    """
    record = store.meetings_db[meeting_id]
    roster = get_roster()

    try:
        tickets = get_open_tickets(record["project_key"])
    except Exception as exc:
        logger.error("meeting=%s could not read open tickets: %s", meeting_id, type(exc).__name__)
        _fail(record, "Could not read the open tickets from Jira")
        return
    record["tickets"] = tickets_by_key(tickets)

    try:
        result = analyze(transcript=record["transcript"], meeting_date=record["meeting_date"],
                         tickets=tickets, roster=roster)
    except AllModelsFailed as exc:
        logger.error("meeting=%s every model failed: %s", meeting_id, exc)
        _fail(record, "AI processing failed")
        return
    except Exception as exc:
        logger.error("meeting=%s AI pipeline failed: %s", meeting_id, type(exc).__name__)
        _fail(record, "AI processing failed")
        return

    record["problems"].extend(result["problems"])

    # AI output is untrusted: every action must satisfy the contract and the checks.
    for raw in result["actions"]:
        try:
            action = Action(**raw)
        except ValidationError as e:
            record["problems"].append({"action": raw,
                                       "reason": "; ".join(err["msg"] for err in e.errors())})
            continue

        reason = check_action(action, record["tickets"], roster)
        if reason:
            record["problems"].append({"action": raw, "reason": reason})
            continue
        if action.assignee:
            action.assignee = resolve_roster_name(action.assignee, roster)  # 'Nishi' -> 'Nishi Kasat'

        action_id = next(store.action_ids)
        stored = action.model_dump()
        stored.update(id=action_id, meeting_id=meeting_id, state="pending")
        store.actions_db[action_id] = stored

    record["model"] = result["model"]
    record["status"] = "ready"
