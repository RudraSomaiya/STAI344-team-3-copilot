"""Turn meeting notes into proposed Jira actions.

The model only proposes. Every action is checked in code (validate_plan) before
anything would be sent to Jira, because PM-39 showed the model will invent issue
keys and write bad queries when left unchecked.
"""

import difflib
import json
import re
import time
from datetime import date
from pathlib import Path
from typing import Literal

import requests
import yaml
from pydantic import BaseModel, Field

OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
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


def extract_actions(transcript, tickets, roster, model="qwen2.5:7b", prompt_version="v1", today=None):
    """Ask the model for an ActionPlan. Returns (plan, seconds)."""
    system = load_prompt(prompt_version).format(
        today=today or date.today().isoformat(),
        roster=", ".join(roster),
        tickets=format_tickets(tickets),
    )
    start = time.perf_counter()
    resp = requests.post(
        OLLAMA_CHAT_URL,
        json={
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": transcript}],
            "format": ActionPlan.model_json_schema(),  # Ollama constrains the output to this schema
            "stream": False,
            "options": {"temperature": 0, "num_ctx": 8192},
        },
        timeout=300,
    )
    resp.raise_for_status()
    plan = ActionPlan.model_validate(json.loads(resp.json()["message"]["content"]))
    return plan, time.perf_counter() - start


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
