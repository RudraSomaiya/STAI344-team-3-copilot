"""One chat() call for every model we benchmark (PM-68).

A model is named by a spec string:
    ollama:qwen2.5:7b                laptop instruct model (a bare name like "qwen2.5:7b" means the same)
    ollama-base:llama3.1:8b-text-q4_K_M   laptop base model, prompted without a chat template
    groq:openai/gpt-oss-20b          Groq free tier
    gemini:gemini-2.5-flash          Gemini free tier
    openrouter:<model id>:free       OpenRouter free models

Groq, Gemini and OpenRouter all speak the OpenAI chat-completions format, so they share one code path.
Keys come from the repo-root .env file.
"""

import copy
import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

OLLAMA_URL = "http://localhost:11434"
CLOUD = {
    # min_gap: seconds between calls, to stay under each free tier's requests-per-minute limit
    # Groq's free tier allows ~8K tokens a minute on gpt-oss; one of our calls is ~2K tokens.
    "groq": {"url": "https://api.groq.com/openai/v1/chat/completions", "key": "GROQ_API_KEY", "min_gap": 15},
    "gemini": {"url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "key": "GEMINI_API_KEY", "min_gap": 6.5},
    "openrouter": {"url": "https://openrouter.ai/api/v1/chat/completions", "key": "OPENROUTER_API_KEY", "min_gap": 3.5},
}
PROVIDERS = {"ollama", "ollama-base", *CLOUD}
RETRY_STATUS = {429, 500, 502, 503, 504}
CLOUD_TIMEOUT = 180  # seconds; an answer slower than this fails the study's 30 s bar anyway
MAX_ATTEMPTS = 6  # Gemini's free tier often answers 503 "high demand" for a minute or two
_last_call = {}


class LLMError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


@dataclass
class ToolCall:
    id: str | None
    name: str
    arguments: dict


@dataclass
class ChatResult:
    content: str
    tool_calls: list = field(default_factory=list)
    assistant_message: dict = field(default_factory=dict)  # append this to the history before tool results
    seconds: float = 0.0
    mode: str = ""  # how JSON output was requested; "json (fallback)" if the strict mode was rejected


def parse_spec(spec):
    """'groq:openai/gpt-oss-20b' -> ('groq', 'openai/gpt-oss-20b'); a bare Ollama name -> ('ollama', name)."""
    prefix, _, rest = spec.partition(":")
    if prefix in PROVIDERS and rest:
        return prefix, rest
    return "ollama", spec


def strict_schema(schema):
    """Make a Pydantic JSON schema acceptable to strict structured-output modes:
    every property required, no extra properties, no defaults."""
    schema = copy.deepcopy(schema)

    def fix(node):
        if isinstance(node, dict):
            node.pop("default", None)
            if node.get("type") == "object" and "properties" in node:
                node["required"] = list(node["properties"])
                node["additionalProperties"] = False
            for value in node.values():
                fix(value)
        elif isinstance(node, list):
            for value in node:
                fix(value)

    fix(schema)
    return schema


def parse_json_object(text):
    """Pull the JSON object out of a reply that may be wrapped in a code fence or chatter."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise
        return json.loads(text[start:end + 1])


def tool_message(spec, call, output):
    """The message that returns a tool's output to the model, in that provider's format."""
    provider, _ = parse_spec(spec)
    if provider == "ollama":
        return {"role": "tool", "tool_name": call.name, "content": output}
    return {"role": "tool", "tool_call_id": call.id, "content": output}


def _with_schema_instructions(messages, schema):
    messages = copy.deepcopy(messages)
    note = "\n\nReply with only a JSON object that matches this JSON schema:\n" + json.dumps(schema)
    if messages and messages[0]["role"] == "system":
        messages[0]["content"] += note
    else:
        messages.insert(0, {"role": "system", "content": note.strip()})
    return messages


def _pace(provider):
    gap = CLOUD.get(provider, {}).get("min_gap", 0)
    wait = _last_call.get(provider, 0) + gap - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last_call[provider] = time.monotonic()


def _post(provider, url, payload, headers=None, timeout=300):
    """POST with pacing and retries on rate limits and server errors.
    Returns (json, seconds spent in requests), so pacing and back-off waits don't count as model latency."""
    spent = 0.0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        _pace(provider)
        start = time.perf_counter()
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
        except requests.Timeout as e:
            # A hung request is recorded as an error, not retried: another wait this long would fail the study anyway.
            raise LLMError(f"{provider}: no answer within {timeout} s") from e
        except requests.ConnectionError as e:
            raise LLMError(f"{provider}: cannot connect ({e.__class__.__name__}). Is it running / are you online?") from e
        spent += time.perf_counter() - start
        if resp.status_code == 200:
            return resp.json(), spent
        if resp.status_code in RETRY_STATUS and attempt < MAX_ATTEMPTS:
            retry_after = resp.headers.get("Retry-After")
            delay = float(retry_after) if retry_after and retry_after.replace(".", "", 1).isdigit() else min(60, 5 * 2 ** attempt)
            time.sleep(delay)
            continue
        raise LLMError(f"{provider} HTTP {resp.status_code}: {resp.text[:300]}", status=resp.status_code)
    raise LLMError(f"{provider}: gave up after {MAX_ATTEMPTS} attempts")


def _ollama_chat(model, messages, schema, tools, structured, extra, timeout):
    payload = {"model": model, "messages": messages, "stream": False,
               "options": {"temperature": 0, "num_ctx": 8192}}
    if tools:
        payload["tools"] = tools
    if schema is not None:
        payload["format"] = schema if structured != "json" else "json"
    payload.update(extra or {})
    data, spent = _post("ollama", f"{OLLAMA_URL}/api/chat", payload, timeout=timeout)
    msg = data["message"]
    calls = [ToolCall(None, tc["function"]["name"], tc["function"].get("arguments") or {}) for tc in msg.get("tool_calls") or []]
    return ChatResult(msg.get("content", ""), calls, msg, spent, mode="schema" if structured != "json" else "json")


def _ollama_base(model, messages, schema, extra, timeout):
    """Base models have no chat template: send one raw prompt, still constrained to the schema."""
    prompt = "\n\n".join(m["content"] for m in messages) + "\n\nJSON:\n"
    payload = {"model": model, "prompt": prompt, "raw": True, "stream": False,
               "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 2048}}
    if schema is not None:
        payload["format"] = schema
    payload.update(extra or {})
    data, spent = _post("ollama", f"{OLLAMA_URL}/api/generate", payload, timeout=timeout)
    return ChatResult(data.get("response", ""), [], {"role": "assistant", "content": data.get("response", "")}, spent, mode="schema (raw prompt)")


def _cloud_chat(provider, model, messages, schema, tools, structured, extra, timeout):
    cfg = CLOUD[provider]
    timeout = min(timeout, CLOUD_TIMEOUT)
    key = os.getenv(cfg["key"], "").strip()
    if not key:
        raise LLMError(f"{cfg['key']} is empty in .env")
    headers = {"Authorization": f"Bearer {key}"}
    payload = {"model": model, "messages": messages, "temperature": 0}
    if tools:
        payload["tools"] = tools
    mode = structured if schema is not None else ""
    if schema is not None:
        if structured == "strict":
            payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "ActionPlan", "schema": strict_schema(schema), "strict": True}}
        elif structured == "schema":
            payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "ActionPlan", "schema": schema}}
        else:  # "json" or "prompt": describe the schema in the prompt
            payload["messages"] = _with_schema_instructions(messages, schema)
            if structured == "json":
                payload["response_format"] = {"type": "json_object"}
    payload.update(extra or {})
    spent = 0.0
    try:
        data, spent = _post(provider, cfg["url"], payload, headers=headers, timeout=timeout)
    except LLMError as e:
        if e.status == 400 and schema is not None and structured in ("strict", "schema"):
            # The model rejected schema mode: retry once in plain JSON mode and record it.
            payload.pop("response_format", None)
            payload["messages"] = _with_schema_instructions(messages, schema)
            payload["response_format"] = {"type": "json_object"}
            data, spent = _post(provider, cfg["url"], payload, headers=headers, timeout=timeout)
            mode = "json (fallback)"
        else:
            raise
    msg = data["choices"][0]["message"]
    calls = []
    for tc in msg.get("tool_calls") or []:
        args = tc["function"].get("arguments") or "{}"
        try:
            args = json.loads(args) if isinstance(args, str) else args
        except json.JSONDecodeError:
            args = {"_unparseable": args}
        calls.append(ToolCall(tc.get("id"), tc["function"]["name"], args))
    return ChatResult(msg.get("content") or "", calls, msg, spent, mode=mode)


def chat(spec, messages, schema=None, tools=None, structured="schema", extra=None, timeout=300):
    """Send one chat turn to the model named by `spec`.

    structured: how to ask for JSON when `schema` is given. "strict" (constrained, cloud only where supported),
    "schema" (json_schema response format, or Ollama's constrained format), "json" (JSON mode plus the schema
    in the prompt), "prompt" (schema in the prompt only). extra: provider-specific payload fields, e.g.
    {"think": False} for qwen3 on Ollama.
    """
    provider, model = parse_spec(spec)
    if provider == "ollama":
        return _ollama_chat(model, messages, schema, tools, structured, extra, timeout)
    if provider == "ollama-base":
        return _ollama_base(model, messages, schema, extra, timeout)
    return _cloud_chat(provider, model, messages, schema, tools, structured, extra, timeout)
