"""PRD v1.2 Teams Workflows Webhook, Roster, and Eligible Tickets API tests."""

from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from backend import store
from backend.main import app
from backend.services.teams_gateway import seed_teams_webhook_from_env
from tests.api_helpers import MEETING, fresh_db, submit  # noqa: F401

client = TestClient(app)

VALID_WEBHOOK = "https://prod-12.westus.logic.azure.com:443/workflows/abc/triggers/manual/paths/invoke"
VALID_POWERPLATFORM_WEBHOOK = "https://default123.environment.api.powerplatform.com/powerautomate/automations/direct/workflows/xyz/triggers/manual/paths/invoke"


class _FakeHttpxResponse:
    def __init__(self, status_code: int, headers: dict | None = None):
        self.status_code = status_code
        self.headers = headers or {}


def test_integrations_status_no_channels(fresh_db):
    r = client.get("/api/v1/integrations")
    assert r.status_code == 200
    body = r.json()
    assert body["wispr_flow"]["connected"] is False
    assert body["microsoft_teams"]["connected"] is False
    assert body["microsoft_teams"]["channels_count"] == 0
    assert body["teams_channels_count"] == 0
    assert body["project_teams_defaults"] == []


def test_add_teams_channel_validates_webhook_url(fresh_db):
    bad_http = client.post(
        "/api/v1/teams/channels",
        json={
            "team_name": "DARN",
            "channel_name": "Minutes",
            "webhook_url": "http://prod-12.westus.logic.azure.com/workflows/abc",
        },
    )
    assert bad_http.status_code == 400
    assert bad_http.json()["error"]["code"] == "INVALID_WEBHOOK_URL"

    bad_host = client.post(
        "/api/v1/teams/channels",
        json={
            "team_name": "DARN",
            "channel_name": "Minutes",
            "webhook_url": "https://evil.example.com/webhook",
        },
    )
    assert bad_host.status_code == 400
    assert bad_host.json()["error"]["code"] == "INVALID_WEBHOOK_URL"


def test_add_list_delete_teams_channels_encrypted(fresh_db):
    r1 = client.post(
        "/api/v1/teams/channels",
        json={
            "team_name": "DARN",
            "channel_name": "Minutes of Meetings",
            "webhook_url": VALID_WEBHOOK,
        },
    )
    assert r1.status_code == 201
    ch1 = r1.json()
    assert "webhook_url" not in ch1
    assert "encrypted_webhook_url" not in ch1
    assert ch1["team_name"] == "DARN"
    assert ch1["channel_name"] == "Minutes of Meetings"

    r2 = client.post(
        "/api/v1/teams/channels",
        json={
            "team_name": "DARN",
            "channel_name": "Sprint Reviews",
            "webhook_url": VALID_POWERPLATFORM_WEBHOOK,
        },
    )
    assert r2.status_code == 201
    ch2 = r2.json()
    # Same team_name reuses team_id
    assert ch2["team_id"] == ch1["team_id"]

    # Check encrypted at rest in SQLite
    db = store.get_db()
    db_rec = db.get_teams_channel(ch1["channel_id"])
    assert db_rec is not None
    assert VALID_WEBHOOK not in db_rec.encrypted_webhook_url
    assert db.get_teams_channel_webhook_url(ch1["channel_id"]) == VALID_WEBHOOK

    # List teams & channels
    teams = client.get("/api/v1/teams/teams")
    assert teams.status_code == 200
    assert teams.json() == [{"id": ch1["team_id"], "display_name": "DARN"}]

    chans = client.get(f"/api/v1/teams/{ch1['team_id']}/channels")
    assert chans.status_code == 200
    assert len(chans.json()) == 2

    # Integrations overview reflects saved channels
    overview = client.get("/api/v1/integrations").json()
    assert overview["microsoft_teams"]["connected"] is True
    assert overview["teams_channels_count"] == 2

    # Set project default
    put_def = client.put(
        "/api/v1/projects/TEST/teams-channel",
        json={
            "team_id": ch1["team_id"],
            "channel_id": ch1["channel_id"],
            "team_name": "DARN",
            "channel_name": "Minutes of Meetings",
        },
    )
    assert put_def.status_code == 200
    assert put_def.json()["project_key"] == "TEST"


def test_teams_post_adaptive_card_idempotency_and_channel_delete(fresh_db):
    ch = client.post(
        "/api/v1/teams/channels",
        json={
            "team_name": "DARN",
            "channel_name": "Minutes of Meetings",
            "webhook_url": VALID_WEBHOOK,
        },
    ).json()

    meeting_id = submit(
        client,
        transcript="# Standup Notes\n- Nishi finished the frontend integration.\n- Dakshya updated Jira.",
    )

    sent_payloads = []
    orig_post = httpx.Client.post

    def fake_post(self, url, *args, **kwargs):
        if str(url).startswith("https://"):
            sent_payloads.append((str(url), kwargs.get("json")))
            return _FakeHttpxResponse(202, headers={"x-ms-workflow-run-id": "run-xyz-999"})
        return orig_post(self, url, *args, **kwargs)

    with patch.object(httpx.Client, "post", fake_post):
        r = client.post(
            f"/api/v1/meetings/{meeting_id}/teams-post",
            json={"team_id": ch["team_id"], "channel_id": ch["channel_id"]},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "sent"
        assert body["message_id"] == "run-xyz-999"
        assert body["web_url"] is None
        assert body["already_posted"] is False

        # Second post to same channel is idempotent
        r_dup = client.post(
            f"/api/v1/meetings/{meeting_id}/teams-post",
            json={"team_id": ch["team_id"], "channel_id": ch["channel_id"]},
        )
        assert r_dup.status_code == 200
        assert r_dup.json()["already_posted"] is True
        assert len(sent_payloads) == 1

    # Verify Adaptive Card structure & heading conversion
    url_sent, card = sent_payloads[0]
    assert url_sent == VALID_WEBHOOK
    assert card["type"] == "message"
    card_content = card["attachments"][0]["content"]
    assert card_content["version"] == "1.4"
    body_blocks = card_content["body"]
    assert "**Standup Notes**" in body_blocks[2]["text"]

    # Delete channel -> past teams_posts history is preserved
    del_resp = client.delete(f"/api/v1/teams/channels/{ch['channel_id']}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True

    posts = client.get(f"/api/v1/meetings/{meeting_id}/teams-post").json()
    assert len(posts) == 1
    assert posts[0]["message_id"] == "run-xyz-999"
    assert posts[0]["status"] == "sent"


def test_teams_post_timeout_marks_unconfirmed_and_requires_confirm(fresh_db):
    ch = client.post(
        "/api/v1/teams/channels",
        json={
            "team_name": "DARN",
            "channel_name": "Minutes of Meetings",
            "webhook_url": VALID_WEBHOOK,
        },
    ).json()
    meeting_id = submit(client)

    orig_post = httpx.Client.post

    def fake_timeout(self, url, *args, **kwargs):
        if str(url).startswith("https://"):
            raise httpx.TimeoutException("timed out")
        return orig_post(self, url, *args, **kwargs)

    with patch.object(httpx.Client, "post", fake_timeout):
        r = client.post(
            f"/api/v1/meetings/{meeting_id}/teams-post",
            json={"team_id": ch["team_id"], "channel_id": ch["channel_id"]},
        )
        assert r.status_code == 504
        assert r.json()["error"]["code"] == "TEAMS_TIMEOUT"

    # Stored as unconfirmed
    posts = client.get(f"/api/v1/meetings/{meeting_id}/teams-post").json()
    assert posts[0]["status"] == "unconfirmed"

    # Retrying without confirm_retry=True is blocked with 409
    r_block = client.post(
        f"/api/v1/meetings/{meeting_id}/teams-post",
        json={"team_id": ch["team_id"], "channel_id": ch["channel_id"]},
    )
    assert r_block.status_code == 409
    assert r_block.json()["error"]["code"] == "TEAMS_POST_UNCONFIRMED"

    # Retrying with confirm_retry=True succeeds
    def fake_retry_ok(self, url, *args, **kwargs):
        if str(url).startswith("https://"):
            return _FakeHttpxResponse(202, headers={"x-ms-workflow-run-id": "run-retry-1"})
        return orig_post(self, url, *args, **kwargs)

    with patch.object(httpx.Client, "post", fake_retry_ok):
        r_ok = client.post(
            f"/api/v1/meetings/{meeting_id}/teams-post",
            json={"team_id": ch["team_id"], "channel_id": ch["channel_id"], "confirm_retry": True},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["status"] == "sent"
        assert r_ok.json()["message_id"] == "run-retry-1"


def test_seed_teams_webhook_from_env(fresh_db, monkeypatch):
    monkeypatch.setenv("TEAMS_WEBHOOK_URL", VALID_WEBHOOK)
    monkeypatch.setenv("TEAMS_TEAM_NAME", "DARN")
    monkeypatch.setenv("TEAMS_CHANNEL_NAME", "Minutes of Meetings")
    seed_teams_webhook_from_env()
    seed_teams_webhook_from_env()  # idempotent
    channels = store.get_db().list_teams_channels()
    assert len(channels) == 1
    assert channels[0].team_name == "DARN"
    assert channels[0].channel_name == "Minutes of Meetings"
