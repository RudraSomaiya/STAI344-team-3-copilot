"""Check the parts that need the outside world. Run from the repo root.

    python -m backend.verify_ai            offline: Rudra's validation code works with the backend
    python -m backend.verify_ai --live     also ask the real model chain (needs keys in .env or Ollama)
    python -m backend.verify_ai --jira     also read the open tickets from Jira (needs JIRA_* in .env)
"""
import asyncio
import os
import sys

from backend import ai_pipeline
from backend.rules import get_roster
from backend.tickets import _STAND_IN, _fetch

TRANSCRIPT = "I started the API endpoint design this morning. Nishi will build the review screen."
SAMPLE = {"evidence": "I started the API endpoint design this morning.", "type": "transition",
          "issue_key": "TEST-1", "target_status": "In Progress"}


def main() -> int:
    roster, tickets = get_roster(), [dict(t) for t in _STAND_IN]
    core, _ = ai_pipeline._load_core()

    plan = core.ActionPlan(actions=[core.Action(**SAMPLE), core.Action(**{**SAMPLE, "issue_key": "TEST-99"})])
    print("validate_plan ->", core.validate_plan(plan, TRANSCRIPT, tickets, roster))
    os.environ["AI_MODE"] = "real"
    print("model chain   ->", ai_pipeline._chain())

    if "--live" in sys.argv:
        try:
            result = ai_pipeline.analyze(TRANSCRIPT, "2026-11-25", tickets, roster)
            print("live model    ->", result["model"])
            print("actions       ->", result["actions"])
            print("problems      ->", result["problems"])
        except ai_pipeline.AllModelsFailed as exc:
            print("FAILED: every model in the chain failed:", exc)
            return 1

    if "--jira" in sys.argv:
        os.environ["JIRA_MODE"] = "real"
        try:
            found = asyncio.run(_fetch("TEST"))
        except Exception as exc:
            print(f"FAILED: could not read tickets from Jira ({type(exc).__name__}: {exc})")
            return 1
        print(f"open tickets  -> {len(found)} found; first: {found[:1]}")

    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
