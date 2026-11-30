"""AI pipeline tests. They use the REAL core/actions.py (extraction prompt, validate_plan)
and replace only the network call core.actions.chat, so no model or key is needed."""
import json

import pytest
from fastapi.testclient import TestClient

from backend import ai_pipeline
from backend.main import app
from core import actions as core_actions
from core.llm import ChatResult, LLMError
from tests.api_helpers import detail, fresh_db  # noqa: F401

client = TestClient(app)

MAIN, BACKUP, LAPTOP = "groq:qwen/qwen3.8-27b", "groq:openai/gpt-oss-120b", "ollama:qwen2.5:7b"
TRANSCRIPT = "I started the API endpoint design this morning. Nishi will build the review screen."
MEETING = {"title": "Standup", "meeting_date": "2026-11-20", "project_key": "TEST",
           "transcript": TRANSCRIPT}

GOOD = {"evidence": "I started the API endpoint design this morning.", "type": "transition",
        "issue_key": "TEST-1", "target_status": "In Progress"}
INVENTED = {"evidence": "I started the API endpoint design this morning.", "type": "update",
            "issue_key": "TEST-99", "summary": "Rename the old ticket"}
NEW_TASK = {"evidence": "Nishi will build the review screen.", "type": "create",
            "summary": "Build the login page", "assignee": "Nishi"}


def reply(*actions):
    return ChatResult(content=json.dumps({"actions": list(actions)}), seconds=0.1, mode="json")


@pytest.fixture
def models(monkeypatch, fresh_db):
    """models({spec: ChatResult or Exception}) scripts the replies; returns the list of calls."""
    monkeypatch.setenv("AI_MODE", "real")
    monkeypatch.delenv("AI_MODELS", raising=False)
    calls = []

    def install(script):
        def fake_chat(spec, messages, schema=None, structured="schema", extra=None, **kwargs):
            calls.append((spec, structured))
            step = script[spec]
            if isinstance(step, Exception):
                raise step
            return step
        monkeypatch.setattr(core_actions, "chat", fake_chat)
        return calls
    return install


def submit():
    response = client.post("/api/v1/meetings", json=MEETING)
    return detail(client, response.json()["meeting_id"])


def test_default_mode_is_mock(monkeypatch, fresh_db):
    monkeypatch.delenv("AI_MODE", raising=False)
    result = ai_pipeline.analyze(TRANSCRIPT, "2026-11-20", [], ["Arya"])
    assert result["model"] == "mock"


def test_main_model_answers_and_is_labelled(models):
    calls = models({MAIN: reply(GOOD)})
    body = submit()
    assert body["status"] == "ready"
    assert body["model"] == MAIN
    assert calls == [(MAIN, "json")]  # JSON mode with the schema in the prompt (PRD 8.2)
    assert [a["issue_key"] for a in body["actions"]] == ["TEST-1"]


def test_real_validation_splits_valid_actions_from_problems(models):
    models({MAIN: reply(GOOD, INVENTED)})
    body = submit()
    assert len(body["actions"]) == 1
    assert len(body["problems"]) == 1
    assert "TEST-99 is not an existing ticket" in body["problems"][0]["reason"]


def test_evidence_that_is_not_in_the_notes_is_dropped(models):
    fake = {**GOOD, "evidence": "We agreed to rewrite everything in Rust."}
    models({MAIN: reply(fake)})
    body = submit()
    assert body["actions"] == []
    assert "evidence quote not found" in body["problems"][0]["reason"]


def test_first_name_assignee_is_stored_as_full_roster_name(models):
    models({MAIN: reply(NEW_TASK)})
    body = submit()
    assert body["actions"][0]["assignee"] == "Nishi Kasat"


def test_rate_limited_main_model_falls_back_to_backup(models):
    calls = models({MAIN: LLMError("groq HTTP 429: slow down", status=429), BACKUP: reply(GOOD)})
    body = submit()
    assert body["status"] == "ready"
    assert body["model"] == BACKUP  # the plan says which model produced it
    assert calls == [(MAIN, "json"), (BACKUP, "strict")]


def test_unparseable_reply_falls_back_to_next_model(models):
    garbage = ChatResult(content="Sure! Here are your tasks...", seconds=0.1, mode="json")
    models({MAIN: garbage, BACKUP: LLMError("timeout"), LAPTOP: reply(GOOD)})
    body = submit()
    assert body["model"] == LAPTOP


def test_missing_key_skips_to_the_next_model(models):
    models({MAIN: LLMError("GROQ_API_KEY is empty in .env"),
            BACKUP: LLMError("GROQ_API_KEY is empty in .env"), LAPTOP: reply(GOOD)})
    assert submit()["model"] == LAPTOP


def test_all_models_failing_marks_the_meeting_failed(models):
    models({MAIN: LLMError("x", status=503), BACKUP: LLMError("x", status=503),
            LAPTOP: LLMError("cannot connect")})
    body = submit()
    assert body["status"] == "failed"
    assert body["error"] == "AI processing failed"
    assert body["actions"] == []


def test_failure_reasons_never_contain_provider_text(models):
    models({MAIN: LLMError("groq HTTP 400: SECRET NOTES TEXT", status=400),
            BACKUP: LLMError("x", status=429), LAPTOP: LLMError("cannot connect")})
    with pytest.raises(ai_pipeline.AllModelsFailed) as info:
        ai_pipeline.analyze(TRANSCRIPT, "2026-11-20", [], ["Arya"])
    assert "HTTP 400" in str(info.value)
    assert "SECRET" not in str(info.value)


def test_models_can_be_chosen_with_ai_models(models, monkeypatch):
    calls = models({LAPTOP: reply(GOOD)})
    monkeypatch.setenv("AI_MODELS", LAPTOP)
    body = submit()
    assert calls == [(LAPTOP, "schema")]
    assert body["model"] == LAPTOP


def test_empty_plan_is_not_a_failure(models):
    models({MAIN: reply()})
    body = submit()
    assert body["status"] == "ready"
    assert body["actions"] == [] and body["problems"] == []


def test_a_missing_laptop_model_says_how_to_download_it(models):
    models({MAIN: LLMError("x", status=401), BACKUP: LLMError("x", status=404),
            LAPTOP: LLMError("ollama HTTP 404", status=404)})
    body = submit()
    assert body["status"] == "failed"
    with pytest.raises(ai_pipeline.AllModelsFailed) as info:
        ai_pipeline.analyze(TRANSCRIPT, "2026-11-20", [], ["Arya"])
    reasons = str(info.value)
    assert "ollama pull qwen2.5:7b" in reasons
    assert "check the API key" in reasons
    assert "model name not found" in reasons
