"""Find the Jira account id of each team member and save them in .env (JIRA_ROSTER_MAP), so the
Copilot can assign tickets to their owners (PRD section 9.4).  Run from the repo root:

    python -m backend.find_accounts

Setup helper only. It makes one read-only user search per name. The Copilot itself reaches Jira
only through the MCP server. Account ids are not secrets.
"""
import json
from pathlib import Path
from typing import Callable, Dict, List, Optional

import requests
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent


def search_users(get, base_url: str, email: str, token: str, query: str) -> List[dict]:
    response = get(f"{base_url.rstrip('/')}/rest/api/3/user/search", params={"query": query, "maxResults": 20},
                   auth=(email, token), timeout=20)
    response.raise_for_status()
    return [u for u in response.json() if u.get("accountType", "atlassian") == "atlassian" and u.get("active", True)]


def pick(name: str, users: List[dict]) -> Optional[dict]:
    """The user whose display name is `name`, or the only user whose first name matches."""
    wanted = " ".join(name.lower().split())
    for user in users:
        if " ".join((user.get("displayName") or "").lower().split()) == wanted:
            return user
    first = [u for u in users if (u.get("displayName") or "").lower().split()[:1] == wanted.split()[:1]]
    return first[0] if len(first) == 1 else None


def write_roster(env_path: Path, mapping: Dict[str, str]) -> None:
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    line = "JIRA_ROSTER_MAP='" + json.dumps(mapping) + "'"
    lines = [line if l.startswith("JIRA_ROSTER_MAP=") else l for l in lines]
    if line not in lines:
        lines.append(line)
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(env_path: Path, roster: List[str], get: Callable = requests.get, say: Callable = print) -> Dict[str, str]:
    values = dotenv_values(env_path)
    base_url, email, token = values.get("JIRA_URL"), values.get("JIRA_USERNAME"), values.get("JIRA_API_TOKEN")
    if not (base_url and email and token):
        say("JIRA_URL, JIRA_USERNAME and JIRA_API_TOKEN must be set in .env first.")
        return {}
    found: Dict[str, str] = {}
    for name in roster:
        try:
            users = search_users(get, base_url, email, token, name.split()[0])
        except Exception as exc:
            say(f"  {name:16s} search failed ({type(exc).__name__}). Check the Jira address, email and token.")
            return {}
        user = pick(name, users)
        if user:
            found[name] = user["accountId"]
            say(f"  {name:16s} -> {user['displayName']}")
        else:
            others = ", ".join(u.get("displayName", "?") for u in users[:5]) or "nobody found"
            say(f"  {name:16s} not matched ({others})")
    if found:
        write_roster(env_path, found)
        say(f"Saved {len(found)} account id(s) to .env as JIRA_ROSTER_MAP.")
    return found


def main() -> int:
    from backend.rules import get_roster

    found = run(ROOT / ".env", get_roster())
    return 0 if found else 1


if __name__ == "__main__":
    raise SystemExit(main())
