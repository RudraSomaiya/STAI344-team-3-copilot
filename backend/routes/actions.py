from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from backend import store
from backend.rules import check_action, get_roster, resolve_roster_name
from backend.schemas.action import Action, ActionEdit, ActionOutcome

router = APIRouter(tags=["actions"])


def get_action_or_404(db, action_id: str):
    action = db.get_action(action_id)
    if action is None:
        raise HTTPException(status_code=404, detail="Action not found")
    return action


@router.patch("/actions/{action_id}", response_model=ActionOutcome)
def edit_action(action_id: str, changes: ActionEdit):
    db = store.get_db()
    action = get_action_or_404(db, action_id)

    if action.state in ("rejected", "applied", "failed"):
        raise HTTPException(status_code=409, detail=f"A {action.state} action cannot be edited")

    updates = changes.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No changes were provided")

    # Build the edited version and run the same checks as for AI output.
    merged = {name: getattr(action, name) for name in store.ACTION_FIELDS}
    merged.update(updates)
    try:
        new_action = Action(**merged)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=[err["msg"] for err in e.errors()])

    roster = get_roster()
    try:
        snapshot = store.get_snapshot(db.get_meeting(action.meeting_id))
    except Exception:
        raise HTTPException(status_code=503, detail={
            "code": "DEPENDENCY_ERROR", "message": "Could not read the open tickets from Jira."})
    reason = check_action(new_action, snapshot, roster)
    if reason:
        raise HTTPException(status_code=422, detail=reason)

    if new_action.assignee:
        new_action.assignee = resolve_roster_name(new_action.assignee, roster)

    # PRD section 13: the repository clears an approval when an approved action is edited.
    db.update_action_fields(action_id, summary=new_action.summary, description=new_action.description,
                            assignee=new_action.assignee, target_status=new_action.target_status,
                            blocker=new_action.blocker)
    if "issue_key" in updates:
        store.set_issue_key(db, action_id, new_action.issue_key)

    return {"message": "Action updated", "action": store.action_view(db.get_action(action_id))}


@router.post("/actions/{action_id}/approve", response_model=ActionOutcome)
def approve_action(action_id: str):
    db = store.get_db()
    action = get_action_or_404(db, action_id)
    if action.state != "pending":
        raise HTTPException(status_code=409, detail=f"Cannot approve an action that is {action.state}")
    return {"message": "Action approved",
            "action": store.action_view(db.update_action_state(action_id, "approved"))}


@router.post("/actions/{action_id}/reject", response_model=ActionOutcome)
def reject_action(action_id: str):
    db = store.get_db()
    action = get_action_or_404(db, action_id)
    if action.state not in ("pending", "approved"):
        raise HTTPException(status_code=409, detail=f"Cannot reject an action that is {action.state}")
    return {"message": "Action rejected",
            "action": store.action_view(db.update_action_state(action_id, "rejected"))}
