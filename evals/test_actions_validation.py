import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from core.actions import Action, ActionPlan, evidence_found, validate_plan

ROSTER = ["Nishi Kasat", "Dakshya Hegde", "Rudra Somaiya"]
TICKETS = [{"key": "PM-39", "status": "In Progress", "summary": "Jira MCP tool-calling test"}]
NOTES = "Rudra: I finished the Jira MCP test. The PR is up for review now."


def problems_for(**fields):
    fields.setdefault("evidence", "The PR is up for review now.")
    return [p for _, p in validate_plan(ActionPlan(actions=[Action(**fields)]), NOTES, TICKETS, ROSTER)]


def test_valid_transition_passes():
    assert problems_for(type="transition", issue_key="PM-39", target_status="In Review") == []


def test_invented_key_is_caught():
    assert "PM-123 is not an existing ticket" in problems_for(type="transition", issue_key="PM-123", target_status="Done")


def test_transition_to_current_status_is_caught():
    assert "PM-39 is already In Progress" in problems_for(type="transition", issue_key="PM-39", target_status="In Progress")


def test_assignee_outside_team_is_caught():
    problems = problems_for(type="create", summary="Prepare slides", assignee="Everyone")
    assert "assignee 'Everyone' is not on the team" in problems


def test_duplicate_create_is_caught():
    assert "possible duplicate of PM-39" in problems_for(type="create", summary="Jira MCP tool calling test")


def test_blocker_needs_a_reason():
    assert "flag_blocker does not say what the blocker is" in problems_for(type="flag_blocker", issue_key="PM-39")


def test_evidence_must_come_from_the_notes():
    assert "evidence quote not found in the notes" in problems_for(
        type="transition", issue_key="PM-39", target_status="Done", evidence="Dakshya merged the backend.")


def test_evidence_allows_small_wording_changes():
    assert evidence_found("the PR is up for review", NOTES)
    assert evidence_found("I finished the Jira MCP tests", NOTES)
