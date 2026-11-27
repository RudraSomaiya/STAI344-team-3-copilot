from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from backend import store
from backend.rules import check_action
from backend.schemas.action import Action, ActionEdit, ActionOutcome

router = APIRouter(tags=["actions"])


def get_action_or_404(action_id: int) -> dict:
    if action_id not in store.actions_db:
        raise HTTPException(status_code=404, detail="Action not found")
    return store.actions_db[action_id]


@router.patch("/actions/{action_id}", response_model=ActionOutcome)
def edit_action(action_id: int, changes: ActionEdit):
    action = get_action_or_404(action_id)

    if action["state"] in ("rejected", "applied"):
        raise HTTPException(status_code=409, detail=f"A {action['state']} action cannot be edited")

    updates = changes.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No changes were provided")

    # Build the edited version and run the same checks as for AI output.
    merged = {name: action[name] for name in Action.model_fields}
    merged.update(updates)
    try:
        new_action = Action(**merged)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=[err["msg"] for err in e.errors()])

    transcript = store.meetings_db[action["meeting_id"]]["transcript"]
    reason = check_action(new_action, transcript)
    if reason:
        raise HTTPException(status_code=422, detail=reason)

    action.update(new_action.model_dump())

    # PRD section 13: editing after approval clears the approval.
    if action["state"] == "approved":
        action["state"] = "pending"

    return {"message": "Action updated", "action": action}


@router.post("/actions/{action_id}/approve", response_model=ActionOutcome)
def approve_action(action_id: int):
    action = get_action_or_404(action_id)
    if action["state"] != "pending":
        raise HTTPException(status_code=409,
                            detail=f"Cannot approve an action that is {action['state']}")
    action["state"] = "approved"
    return {"message": "Action approved", "action": action}


@router.post("/actions/{action_id}/reject", response_model=ActionOutcome)
def reject_action(action_id: int):
    action = get_action_or_404(action_id)
    if action["state"] not in ("pending", "approved"):
        raise HTTPException(status_code=409,
                            detail=f"Cannot reject an action that is {action['state']}")
    action["state"] = "rejected"
    return {"message": "Action rejected", "action": action}
