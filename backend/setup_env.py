"""Fill in .env without editing it by hand.  Run from the repo root:  python -m backend.setup_env

Secrets are typed hidden and never printed. Press Enter to keep a value that is already set.
"""
import getpass
from pathlib import Path
from typing import Callable, List, Optional
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent

QUESTIONS = [
    ("GROQ_API_KEY", "Groq API key (create one at https://console.groq.com/keys)", True),
    ("JIRA_URL", "Jira site address, for example https://yourteam.atlassian.net", False),
    ("JIRA_USERNAME", "Email address of your Atlassian account", False),
    ("JIRA_API_TOKEN", "Jira API token (https://id.atlassian.com/manage-profile/security/api-tokens)", True),
]
FIXED = {"AI_MODE": "real", "JIRA_MODE": "real"}


def clean_jira_url(value: str) -> str:
    """A pasted board address becomes the site address: https://x.atlassian.net/jira/... -> https://x.atlassian.net"""
    value = value.strip()
    if value and "://" not in value:
        value = "https://" + value
    parsed = urlparse(value)
    return f"{parsed.scheme}://{parsed.netloc}" if parsed.netloc else value


def get_value(lines: List[str], key: str) -> Optional[str]:
    for line in lines:
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1].strip().strip('"') or None
    return None


def set_value(lines: List[str], key: str, value: str) -> List[str]:
    text = f'"{value}"' if (" " in value or "#" in value) else value
    out, done = [], False
    for line in lines:
        if line.startswith(f"{key}=") and not done:
            out.append(f"{key}={text}")
            done = True
        else:
            out.append(line)
    if not done:
        out.append(f"{key}={text}")
    return out


def run(env_path: Path, template_path: Path,
        ask: Callable[[str], str] = input,
        ask_secret: Callable[[str], str] = getpass.getpass,
        say: Callable[[str], None] = print) -> List[str]:
    """Writes env_path. Returns the names of the settings that are still empty."""
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()
    elif template_path.exists():
        lines = template_path.read_text(encoding="utf-8").splitlines()
    else:
        lines = []

    for key, label, secret in QUESTIONS:
        hint = " [already set, Enter keeps it]" if get_value(lines, key) else ""
        answer = (ask_secret if secret else ask)(f"{label}{hint}: ").strip()
        if answer:
            lines = set_value(lines, key, clean_jira_url(answer) if key == "JIRA_URL" else answer)
    for key, value in FIXED.items():
        lines = set_value(lines, key, value)

    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    say("")
    missing = []
    for key, _, _ in QUESTIONS:
        ok = bool(get_value(lines, key))
        say(f"  {key:16s} {'set' if ok else 'EMPTY'}")
        if not ok:
            missing.append(key)
    gitignore = env_path.parent / ".gitignore"
    if gitignore.exists() and ".env" not in gitignore.read_text(encoding="utf-8").splitlines():
        say("WARNING: .env is not listed in .gitignore. Do not commit it.")
    say("Saved to .env (git-ignored). Next: python -m backend.demo_run")
    return missing


def main() -> int:
    missing = run(ROOT / ".env", ROOT / ".env.example")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
