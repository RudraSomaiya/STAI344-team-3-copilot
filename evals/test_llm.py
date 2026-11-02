"""Tests for core/llm.py with faked HTTP replies: no keys, network or model needed."""

import json
import os
import sys

import pytest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import core.llm as llm
from core.actions import ActionPlan


class FakeResponse:
    def __init__(self, status, body, headers=None):
        self.status_code, self._body, self.headers = status, body, headers or {}
        self.text = json.dumps(body)

    def json(self):
        return self._body


@pytest.fixture(autouse=True)
def no_pacing(monkeypatch):
    monkeypatch.setattr(llm, "_pace", lambda provider: None)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


def openai_reply(content="", tool_calls=None):
    msg = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return FakeResponse(200, {"choices": [{"message": msg}]})


def test_parse_spec():
    assert llm.parse_spec("groq:openai/gpt-oss-20b") == ("groq", "openai/gpt-oss-20b")
    assert llm.parse_spec("qwen2.5:7b") == ("ollama", "qwen2.5:7b")
    assert llm.parse_spec("ollama:qwen2.5:7b") == ("ollama", "qwen2.5:7b")
    assert llm.parse_spec("openrouter:meta-llama/llama-3.2-3b-instruct:free") == ("openrouter", "meta-llama/llama-3.2-3b-instruct:free")


def test_strict_schema_requires_every_field():
    strict = llm.strict_schema(ActionPlan.model_json_schema())
    action = strict["$defs"]["Action"]
    assert set(action["required"]) == set(action["properties"])
    assert action["additionalProperties"] is False
    assert "default" not in json.dumps(strict)
    assert ActionPlan.model_json_schema()["$defs"]["Action"].get("additionalProperties") is None  # original untouched


def test_parse_json_object_handles_fences_and_chatter():
    assert llm.parse_json_object('```json\n{"actions": []}\n```') == {"actions": []}
    assert llm.parse_json_object('Sure! Here it is: {"actions": []} Hope that helps.') == {"actions": []}
    with pytest.raises(ValueError):
        llm.parse_json_object("no json here")


def test_cloud_schema_mode_sends_strict_schema(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    sent = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        sent.update(url=url, payload=json, headers=headers)
        return openai_reply('{"actions": []}')

    monkeypatch.setattr(llm.requests, "post", fake_post)
    result = llm.chat("groq:openai/gpt-oss-20b", [{"role": "user", "content": "hi"}],
                      schema=ActionPlan.model_json_schema(), structured="strict")
    assert result.content == '{"actions": []}' and result.mode == "strict"
    assert sent["payload"]["response_format"]["json_schema"]["strict"] is True
    assert sent["headers"]["Authorization"] == "Bearer test-key"


def test_cloud_falls_back_to_json_mode_on_400(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = []

    def fake_post(url, json=None, headers=None, timeout=None):
        calls.append(json)
        if len(calls) == 1:
            return FakeResponse(400, {"error": "response_format json_schema not supported"})
        return openai_reply('{"actions": []}')

    monkeypatch.setattr(llm.requests, "post", fake_post)
    result = llm.chat("gemini:gemini-2.5-flash", [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}],
                      schema=ActionPlan.model_json_schema(), structured="schema")
    assert result.mode == "json (fallback)"
    assert calls[1]["response_format"] == {"type": "json_object"}
    assert "JSON schema" in calls[1]["messages"][0]["content"]


def test_cloud_retries_on_429(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    replies = [FakeResponse(429, {"error": "slow down"}, {"Retry-After": "1"}), openai_reply("ok")]
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: replies.pop(0))
    assert llm.chat("openrouter:some/model:free", [{"role": "user", "content": "hi"}]).content == "ok"


def test_cloud_tool_calls_are_parsed(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    tc = [{"id": "call_1", "type": "function", "function": {"name": "jira_get_issue", "arguments": '{"issue_key": "TEST-1"}'}}]
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: openai_reply("", tc))
    result = llm.chat("groq:openai/gpt-oss-20b", [{"role": "user", "content": "hi"}], tools=[{"type": "function"}])
    call = result.tool_calls[0]
    assert (call.id, call.name, call.arguments) == ("call_1", "jira_get_issue", {"issue_key": "TEST-1"})
    assert llm.tool_message("groq:openai/gpt-oss-20b", call, "done") == {"role": "tool", "tool_call_id": "call_1", "content": "done"}


def test_ollama_tool_message_format():
    call = llm.ToolCall(None, "jira_search", {})
    assert llm.tool_message("qwen2.5:7b", call, "x") == {"role": "tool", "tool_name": "jira_search", "content": "x"}


def test_missing_key_gives_a_clear_error(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    with pytest.raises(llm.LLMError, match="GROQ_API_KEY is empty"):
        llm.chat("groq:openai/gpt-oss-20b", [{"role": "user", "content": "hi"}])


def test_hung_request_becomes_an_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def hang(*a, **k):
        raise llm.requests.ReadTimeout("read timed out")

    monkeypatch.setattr(llm.requests, "post", hang)
    with pytest.raises(llm.LLMError, match="no answer within 180 s"):
        llm.chat("gemini:gemini-3.8-flash", [{"role": "user", "content": "hi"}])
