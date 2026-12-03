"""Turn meeting notes into proposed Jira actions.

The model only proposes. Every action is checked in code (validate_plan) before
anything would be sent to Jira, because PM-39 showed the model will invent issue
keys and write bad queries when left unchecked.
"""

import difflib
import re
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, ValidationError

from core.llm import chat, parse_json_object

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"

Status = Literal["To Do", "In Progress", "In Review", "Done"]


class Action(BaseModel):
    # Evidence comes first so the model quotes the notes before deciding what to do.
    evidence: str = Field(description="The exact sentence from the notes that this action is based on.")
    type: Literal["create", "update", "transition", "flag_blocker"]
    issue_key: str | None = Field(None, description="Key of an existing ticket. Null when creating.")
    summary: str | None = Field(None, description="Title for a new ticket, or the new title for an update.")
    description: str | None = None
    assignee: str | None = Field(None, description="One name from the team roster, or null.")
    target_status: Status | None = Field(None, description="Only for transition.")
    blocker: str | None = Field(None, description="Only for flag_blocker: what is blocking the work.")


class ActionPlan(BaseModel):
    actions: list[Action]


def load_prompt(version="v1"):
    with open(PROMPTS_DIR / f"transcript_to_actions_{version}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)["system_prompt"]


def format_tickets(tickets):
    if not tickets:
        return "(no existing tickets)"
    return "\n".join(f"- {t['key']} [{t['status']}] {t['summary']} (assignee: {t.get('assignee') or 'none'})" for t in tickets)


def build_messages(transcript, tickets, roster, prompt_version="v1", today=None, meeting_type=None):
    # Prompts without a {meeting_type} placeholder (v1 to v4) ignore it.
    system = load_prompt(prompt_version).format(
        today=today or date.today().isoformat(),
        meeting_type=(meeting_type or "not given").replace("_", " "),
        roster=", ".join(roster),
        tickets=format_tickets(tickets),
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": transcript}]


def extract_actions_detailed(transcript, tickets, roster, model="qwen2.5:7b", prompt_version="v1",
                             today=None, structured="schema", extra=None, meeting_type=None):
    """Ask the model for an ActionPlan without raising on bad output.

    Returns a dict: plan (ActionPlan or None), seconds, mode (how JSON was requested),
    error (why the reply could not be used, or None) and raw (the reply text).
    `model` is a core.llm spec such as "qwen2.5:7b" or "groq:openai/gpt-oss-20b".
    `meeting_type` is a PRD 7.4 value such as "standup" or "sprint_planning"; prompt v5 uses it.
    """
    messages = build_messages(transcript, tickets, roster, prompt_version, today, meeting_type)
    result = chat(model, messages, schema=ActionPlan.model_json_schema(), structured=structured, extra=extra)
    out = {"plan": None, "seconds": result.seconds, "mode": result.mode, "error": None, "raw": result.content}
    try:
        out["plan"] = ActionPlan.model_validate(parse_json_object(result.content))
    except (ValueError, ValidationError) as e:  # JSONDecodeError is a ValueError
        out["error"] = f"unparseable output: {str(e).splitlines()[0][:160]}"
    return out


def extract_actions(transcript, tickets, roster, model="qwen2.5:7b", prompt_version="v1", today=None):
    """Ask the model for an ActionPlan. Returns (plan, seconds); raises ValueError on unusable output."""
    out = extract_actions_detailed(transcript, tickets, roster, model, prompt_version, today)
    if out["error"]:
        raise ValueError(out["error"])
    return out["plan"], out["seconds"]


def _normalize(text):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text.lower())).strip()


def evidence_found(evidence, transcript, threshold=0.85):
    """True if the quote appears in the notes, allowing small wording differences."""
    quote, notes = _normalize(evidence), _normalize(transcript)
    if not quote:
        return False
    if quote in notes:
        return True
    words, n = notes.split(), len(quote.split())
    windows = (" ".join(words[i:i + n]) for i in range(max(1, len(words) - n + 1)))
    return any(difflib.SequenceMatcher(None, quote, w).ratio() >= threshold for w in windows)


def validate_plan(plan, transcript, tickets, roster):
    """Return a list of (action_index, problem) for anything that must not reach Jira."""
    by_key = {t["key"]: t for t in tickets}
    names = {n.split()[0].lower() for n in roster}
    problems = []
    for i, a in enumerate(plan.actions):
        if a.type == "create":
            if a.issue_key:
                problems.append((i, f"create should not reference {a.issue_key}"))
            if not a.summary:
                problems.append((i, "create has no summary"))
            else:
                for t in tickets:
                    if difflib.SequenceMatcher(None, _normalize(a.summary), _normalize(t["summary"])).ratio() >= 0.8:
                        problems.append((i, f"possible duplicate of {t['key']}"))
        elif not a.issue_key:
            problems.append((i, f"{a.type} has no issue_key"))
        elif a.issue_key not in by_key:
            problems.append((i, f"{a.issue_key} is not an existing ticket"))
        if a.type == "transition":
            if not a.target_status:
                problems.append((i, "transition has no target_status"))
            elif a.issue_key in by_key and by_key[a.issue_key]["status"] == a.target_status:
                problems.append((i, f"{a.issue_key} is already {a.target_status}"))
        if a.type == "flag_blocker" and not a.blocker:
            problems.append((i, "flag_blocker does not say what the blocker is"))
        if a.assignee and a.assignee.split()[0].lower() not in names:
            problems.append((i, f"assignee {a.assignee!r} is not on the team"))
        if not evidence_found(a.evidence, transcript):
            problems.append((i, "evidence quote not found in the notes"))
    return problems
