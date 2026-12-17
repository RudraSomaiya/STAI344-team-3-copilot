"""Check that the Teams webhook in .env still posts.  Run from the repo root:

    python -m backend.teams_smoke

Sends one small "[TEST] Jira Copilot connection check" card to TEAMS_WEBHOOK_URL,
using the same client as the server (PRD v1.2 section 11.2). It prints the result
and the workflow run ID, never the URL: the URL is a secret.
"""
import os
import sys

from dotenv import load_dotenv

from backend.integrations.teams_client import TeamsClient, TeamsClientError, validate_webhook_url


def main() -> int:
    load_dotenv()
    url = (os.getenv("TEAMS_WEBHOOK_URL") or "").strip()
    team = (os.getenv("TEAMS_TEAM_NAME") or "DARN").strip()
    channel = (os.getenv("TEAMS_CHANNEL_NAME") or "Minutes of Meetings").strip()
    if not url:
        print("TEAMS_WEBHOOK_URL is not set in .env. See .env.example for how to get one.")
        return 2
    try:
        validate_webhook_url(url)
        client = TeamsClient()
        posted = client.post_webhook_card(url, client.format_test_card(team, channel))
    except TeamsClientError as exc:
        print(f"FAILED {exc.code}: {exc.message}")
        return 1
    print(f"OK: Teams accepted the test card for {team} / {channel}.")
    print(f"Workflow run ID: {posted.get('message_id') or '(none returned)'}")
    print("Check the channel: the card should appear within a few seconds.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
