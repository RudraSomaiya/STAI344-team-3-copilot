"""One real run, end to end: notes -> AI -> review -> Jira.  Run from the repo root:

    python -m backend.demo_run                  asks before anything is written to Jira
    python -m backend.demo_run --notes my.txt   use your own meeting notes
    python -m backend.demo_run --yes            do not ask

It uses the same code as the server, with the real models and the real Jira TEST project.
Settings come from .env (see python -m backend.setup_env).
"""
import argparse
import os
import shutil
import sys
import time
from datetime import date
from pathlib import Path
from typing import Callable, List

from dotenv import load_dotenv

SAMPLE = ("Standup, Tuesday 1 December. Nishi will build the review screen for the Copilot. "
          "Dakshya is writing the Jira integration tests. Rudra is tuning the extraction prompt, "
          "and Arya is connecting the backend to the database.")


def _leaf(exc: BaseException) -> BaseException:
    """The real error inside an ExceptionGroup (the Jira connector reports errors that way)."""
    while getattr(exc, "exceptions", None):
        exc = exc.exceptions[0]
    return exc


def explain(exc: Exception) -> str:
    inner = _leaf(exc)
    text = f"{type(inner).__name__}: {inner}"
    low = text.lower()
    if inner is not exc:
        return (text + "\n  -> The Jira connector (uvx mcp-atlassian) could not start or lost its connection."
                "\n     Read the lines printed above this message. The first run downloads the connector,"
                " so you need internet access.")
    if "401" in low or "unauthorized" in low:
        return text + "\n  -> Jira rejected the login. Check JIRA_USERNAME (your email) and JIRA_API_TOKEN."
    if "uvx" in low or isinstance(exc, FileNotFoundError):
        return text + "\n  -> The Jira connector needs uvx. Run: pip install uv"
    if "project" in low and ("exist" in low or "not found" in low):
        return text + "\n  -> The TEST project was not found. Ask Dakshya which project key to use."
    return text


def preflight(say: Callable[[str], None] = print) -> bool:
    """Checks the settings a live run needs. Prints what to fix."""
    from backend.jira.config import ConfigurationError, JiraConfig

    ok = True
    if not os.getenv("GROQ_API_KEY"):
        say("NOTE: no GROQ_API_KEY. Only the laptop model (Ollama) can answer.")
    try:
        JiraConfig.from_env().validate_credentials()
    except ConfigurationError as exc:
        say(f"MISSING: {exc}\n  -> Run: python -m backend.setup_env")
        ok = False
    if not shutil.which("uvx"):
        say("MISSING: uvx (the Jira connector starts with it).\n  -> Run: pip install uv")
        ok = False
    return ok


def _describe(action: dict) -> str:
    what = (action.get("summary") or action.get("blocker")
            or (f"move to {action['target_status']}" if action.get("target_status") else ""))
    who = f"  [{action['assignee']}]" if action.get("assignee") else ""
    return f"{action['type']:12s} {action.get('issue_key') or '(new ticket)':12s} {what}{who}"


def run_demo(client, transcript: str, assume_yes: bool = False,
             say: Callable[[str], None] = print, ask: Callable[[str], str] = input) -> int:
    project = client.get("/api/v1/projects").json()[0]
    say(f"1. Submitting the notes to project {project} ...")
    response = client.post("/api/v1/meetings", json={
        "title": "Live demo run", "meeting_date": date.today().isoformat(),
        "project_key": project, "transcript": transcript})
    if response.status_code != 202:
        say(f"The API refused the notes: {response.text}")
        return 1
    meeting_id = response.json()["meeting_id"]

    for _ in range(180):  # the AI can take a while
        meeting = client.get(f"/api/v1/meetings/{meeting_id}").json()
        if meeting["status"] != "processing":
            break
        time.sleep(1)

    if meeting["status"] == "failed":
        say(f"2. The meeting failed: {meeting['error']}")
        say("   -> Run: python -m backend.verify_ai --live   (it names the model that failed)")
        say("   -> And: python -m backend.verify_ai --jira")
        return 1

    say(f"2. The AI ({meeting['model']}) proposed {len(meeting['actions'])} action(s):")
    for number, action in enumerate(meeting["actions"], 1):
        say(f"   {number}. {_describe(action)}")
        say(f'      from the notes: "{action["evidence"]}"')
    for problem in meeting["problems"]:
        say(f"   dropped by the checks: {problem['reason']}")
    if not meeting["actions"]:
        say("   Nothing to do. Nothing was written to Jira.")
        return 0

    if not assume_yes:
        answer = ask(f"3. Approve all {len(meeting['actions'])} and write them to Jira project {project}? (yes/no): ")
        if answer.strip().lower() not in ("y", "yes"):
            say("   Nothing was written to Jira.")
            return 0
    for action in meeting["actions"]:
        client.post(f"/api/v1/actions/{action['id']}/approve")

    say("4. Writing to Jira and reading every ticket back ...")
    applied = client.post(f"/api/v1/meetings/{meeting_id}/apply")
    if applied.status_code != 200:
        say(f"   Apply failed: {applied.json()['error']['message']}")
        return 1
    body = applied.json()
    for result in body["results"]:
        if result["outcome"] == "success":
            say(f"   OK      {result['action_type']:12s} {result['jira_key']}  {result['jira_url']}"
                f"  (read back: {'yes' if result['verified_readback'] else 'no'})")
        else:
            say(f"   FAILED  {result['action_type']:12s} {result['safe_error_code']}: {result['error']}")
    say(f"Done: {body['applied_count']} written, {body['failed_count']} failed. Meeting id: {meeting_id}")
    return 0 if body["failed_count"] == 0 else 1


def main(argv: List[str] = None) -> int:
    parser = argparse.ArgumentParser(description="One live run: notes -> AI -> approve -> Jira")
    parser.add_argument("--notes", help="text file with meeting notes")
    parser.add_argument("--yes", action="store_true", help="write to Jira without asking")
    args = parser.parse_args(argv)

    load_dotenv()
    os.environ["AI_MODE"] = "real"
    os.environ["JIRA_MODE"] = "real"
    if not preflight():
        return 1

    from fastapi.testclient import TestClient

    from backend.main import app
    from backend.tickets import get_open_tickets
    from backend.rules import get_allowed_projects

    transcript = Path(args.notes).read_text(encoding="utf-8") if args.notes else SAMPLE
    print(f"Reading the open tickets of {get_allowed_projects()[0]} from Jira ...")
    try:
        found = get_open_tickets(get_allowed_projects()[0])
    except Exception as exc:
        print("Could not read the tickets from Jira.\n  " + explain(exc))
        return 1
    keys = ", ".join(t["key"] for t in found[:12]) + (" ..." if len(found) > 12 else "")
    print(f"  {len(found)} open ticket(s) found" + (f": {keys}" if found else "."))

    with TestClient(app) as client:  # one session, so the Jira connection is reused
        return run_demo(client, transcript, assume_yes=args.yes)


if __name__ == "__main__":
    sys.exit(main())
