"""PM-150: the Teams webhook path cannot double-post, get stuck, leak its URL or drift
from its preview (PRD v1.2 section 11.2)."""

import json
import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from backend import store
from backend.integrations.teams_client import (
    MAX_CARD_PAYLOAD_BYTES,
    SHORTENED_NOTE,
    TeamsClient,
    fit_summary,
)
from backend.main import app
from tests.api_helpers import fresh_db, submit  # noqa: F401

client = TestClient(app)

WEBHOOK = "https://prod-12.westus.logic.azure.com:443/workflows/abc/triggers/manual/paths/invoke?sig=SECRET123"


class _Resp:
    def __init__(self, status_code, headers=None):
        self.status_code = status_code
        self.headers = headers or {}


def _ok(self, url, **kw):
    return _Resp(202, {"x-ms-workflow-run-id": "run-1"})


def _channel():
    r = client.post("/api/v1/teams/channels", json={
        "team_name": "DARN", "channel_name": "Minutes of Meetings", "webhook_url": WEBHOOK,
    })
    assert r.status_code == 201, r.text
    return r.json()


def _post(meeting_id, ch, **extra):
    return client.post(
        f"/api/v1/meetings/{meeting_id}/teams-post",
        json={"team_id": ch["team_id"], "channel_id": ch["channel_id"], **extra},
    )


def test_two_requests_at_once_post_only_once(fresh_db):
    ch = _channel()
    meeting_id = submit(client)
    calls = []

    def slow_post(self, url, **kw):
        calls.append(url)
        time.sleep(0.4)
        return _Resp(202, {"x-ms-workflow-run-id": "run-race"})

    results = []

    def worker():
        results.append(TestClient(app).post(
            f"/api/v1/meetings/{meeting_id}/teams-post",
            json={"team_id": ch["team_id"], "channel_id": ch["channel_id"]},
        ))

    with patch.object(httpx.Client, "post", slow_post):
        threads = [threading.Thread(target=worker) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    assert len(calls) == 1
    codes = sorted(r.status_code for r in results)
    assert codes == [200, 409]
    loser = next(r for r in results if r.status_code == 409)
    assert loser.json()["error"]["code"] == "TEAMS_POST_IN_PROGRESS"


def test_stale_sending_becomes_unconfirmed_and_needs_confirmation(fresh_db):
    ch = _channel()
    meeting_id = submit(client)
    old = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    store.get_db().save_teams_post(
        meeting_id=meeting_id, team_id=ch["team_id"], channel_id=ch["channel_id"],
        posted_by="webhook", status="sending", posted_at=old,
    )

    with patch.object(httpx.Client, "post", _ok) as _:
        blocked = _post(meeting_id, ch)
        assert blocked.status_code == 409
        assert blocked.json()["error"]["code"] == "TEAMS_POST_UNCONFIRMED"

        ok = _post(meeting_id, ch, confirm_retry=True)
        assert ok.status_code == 200
        assert ok.json()["status"] == "sent"


def test_fresh_sending_is_not_taken_over(fresh_db):
    ch = _channel()
    meeting_id = submit(client)
    store.get_db().save_teams_post(
        meeting_id=meeting_id, team_id=ch["team_id"], channel_id=ch["channel_id"],
        posted_by="webhook", status="sending",
    )
    with patch.object(httpx.Client, "post", _ok):
        r = _post(meeting_id, ch, confirm_retry=True)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "TEAMS_POST_IN_PROGRESS"


def test_unexpected_error_marks_failed_and_retry_works(fresh_db):
    ch = _channel()
    meeting_id = submit(client)

    def boom(self, url, **kw):
        raise ValueError("unexpected")

    with patch.object(httpx.Client, "post", boom):
        r = _post(meeting_id, ch)
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "TEAMS_POST_FAILED"
    assert store.get_db().get_teams_post(meeting_id, ch["channel_id"]).status == "failed"

    with patch.object(httpx.Client, "post", _ok):
        again = _post(meeting_id, ch)
    assert again.status_code == 200
    assert again.json()["status"] == "sent"


def test_card_rejected_and_rate_limited_codes(fresh_db):
    ch = _channel()
    meeting_id = submit(client)

    with patch.object(httpx.Client, "post", lambda self, url, **kw: _Resp(400)):
        r = _post(meeting_id, ch)
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "TEAMS_CARD_REJECTED"

    with patch.object(httpx.Client, "post", lambda self, url, **kw: _Resp(429, {"retry-after": "30"})):
        r = _post(meeting_id, ch)
    assert r.status_code == 429
    err = r.json()["error"]
    assert err["code"] == "TEAMS_RATE_LIMITED"
    assert "30" in json.dumps(err)


def test_errors_and_lists_never_contain_the_webhook_url(fresh_db):
    ch = _channel()
    meeting_id = submit(client)
    with patch.object(httpx.Client, "post", lambda self, url, **kw: _Resp(500)):
        r = _post(meeting_id, ch)
    with patch.object(httpx.Client, "post", lambda self, url, **kw: _Resp(404)):
        t = client.post(f"/api/v1/teams/channels/{ch['channel_id']}/test")
    listed = client.get("/api/v1/teams/channels")
    for resp in (r, t, listed):
        assert "SECRET123" not in resp.text
        assert "logic.azure.com" not in resp.text
    assert logging.getLogger("httpx").level >= logging.WARNING
    assert logging.getLogger("httpcore").level >= logging.WARNING


def test_send_test_card_writes_no_post_record(fresh_db):
    ch = _channel()
    meeting_id = submit(client)
    sent = []

    def capture(self, url, *, json=None, **kw):
        sent.append(json)
        return _Resp(202, {"x-ms-workflow-run-id": "run-test"})

    with patch.object(httpx.Client, "post", capture):
        r = client.post(f"/api/v1/teams/channels/{ch['channel_id']}/test")
    assert r.status_code == 200
    assert r.json() == {"ok": True, "channel_id": ch["channel_id"], "status": "sent", "message_id": "run-test"}
    assert sent[0]["attachments"][0]["content"]["body"][0]["text"].startswith("[TEST]")
    assert client.get(f"/api/v1/meetings/{meeting_id}/teams-post").json() == []

    missing = client.post("/api/v1/teams/channels/nope/test")
    assert missing.status_code == 404


def test_preview_is_exactly_what_the_card_shows(fresh_db):
    meeting_id = submit(client, transcript="# Standup\n- Nishi finished the review page.")
    sent = []

    def capture(self, url, *, json=None, **kw):
        sent.append(json)
        return _Resp(202, {"x-ms-workflow-run-id": "run-p"})

    preview = client.get(f"/api/v1/meetings/{meeting_id}/teams-preview")
    assert preview.status_code == 200
    text = preview.json()["text"]
    assert preview.json()["shortened"] is False

    ch = _channel()
    with patch.object(httpx.Client, "post", capture):
        assert _post(meeting_id, ch).status_code == 200
    body = sent[0]["attachments"][0]["content"]["body"]
    facts = "\n".join(f"{f['title']}: {f['value']}" for f in body[1]["facts"])
    assert text == f"{body[0]['text']}\n{facts}\n\n{body[2]['text']}"
    assert "**Standup**" in text and "Project: " in text

    assert client.get("/api/v1/meetings/nope/teams-preview").status_code == 404


def test_oversized_summary_is_shortened_under_the_limit():
    summary = "\n".join(f"Line {i}: the team discussed the release plan in detail é" for i in range(2000))
    card, preview = TeamsClient.build_minutes("Big meeting", "standup", "2026-12-17", "TEST", summary)
    size = len(json.dumps(card, ensure_ascii=True).encode())
    assert size <= MAX_CARD_PAYLOAD_BYTES
    assert preview.endswith(SHORTENED_NOTE)
    assert card["attachments"][0]["content"]["body"][2]["text"].endswith(SHORTENED_NOTE)
    # Cut at a line break, so no half lines.
    kept = card["attachments"][0]["content"]["body"][2]["text"].split("\n\n" + SHORTENED_NOTE)[0]
    assert kept.splitlines()[-1].endswith("é")


def test_fit_summary_leaves_short_text_alone():
    assert fit_summary("short notes", 1000) == "short notes"
