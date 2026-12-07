"""The ONLY file that talks to Rudra's core/actions.py and core/llm.py.

Real shapes (read from the repo):
  core.actions.extract_actions_detailed(...) -> {"plan": ActionPlan | None, "error": str | None, ...}
      raises core.llm.LLMError on HTTP errors, timeouts, a missing key or no connection
  core.actions.validate_plan(plan, transcript, tickets, roster) -> [(action_index, problem), ...]

core.llm.chat() talks to ONE model, so the fallback chain of PRD section 8.2 lives here.

Settings (environment or .env):
  AI_MODE=real            use the real models; anything else uses the built-in mock
  AI_MODELS=a,b,c         model chain, first one is tried first (default: the PRD chain below)
  AI_PROMPT_VERSION=v1    prompt version in prompts/transcript_to_actions_<version>.yaml
"""
import importlib
import os
from typing import Dict, List

from backend.mock_ai import generate_mock_plan

# PRD section 8.2: main model, cloud backup, laptop fallback.
DEFAULT_CHAIN = ["groq:qwen/qwen3.8-27b", "groq:openai/gpt-oss-120b", "ollama:qwen2.5:7b"]

# How each model is asked for JSON (PRD section 8.2). Strict schema mode made the
# main model return empty lists, so it uses plain JSON mode with the schema in the prompt.
STRUCTURED_MODE = {"groq:qwen/qwen3.8-27b": "json", "groq:openai/gpt-oss-120b": "strict"}


class AIPipelineError(Exception):
    pass


class AllModelsFailed(AIPipelineError):
    def __init__(self, attempts: List[str]):
        super().__init__("; ".join(attempts) or "no model is configured")
        self.attempts = attempts


def _load_core():
    return importlib.import_module("core.actions"), importlib.import_module("core.llm")


def _chain() -> List[str]:
    raw = os.getenv("AI_MODELS", "")
    models = [m.strip() for m in raw.split(",") if m.strip()]
    return models or list(DEFAULT_CHAIN)


def _why(spec: str, exc: Exception) -> str:
    # Never include provider response text: it can echo parts of the notes.
    status = getattr(exc, "status", None)
    if not status:
        return str(exc)[:120]
    provider, _, name = spec.partition(":")
    if provider in ("groq", "gemini", "openrouter"):
        not_found = "model name not found for this provider"
    else:  # a laptop model served by Ollama, with or without the "ollama:" prefix
        not_found = f"model not downloaded, run: ollama pull {name if provider == 'ollama' else spec}"
    hint = {401: "check the API key", 403: "check the API key", 404: not_found}.get(status)
    return f"HTTP {status}" + (f" ({hint})" if hint else "")


def _extract_with_fallback(core, llm, transcript, tickets, roster, meeting_date, meeting_type):
    attempts = []
    for spec in _chain():
        try:
            out = core.extract_actions_detailed(
                transcript, tickets, roster, model=spec,
                prompt_version=os.getenv("AI_PROMPT_VERSION", "v4"),
                today=meeting_date, structured=STRUCTURED_MODE.get(spec, "schema"),
                meeting_type=meeting_type)
        except llm.LLMError as exc:  # HTTP 429/5xx after retries, no answer in time, no key, no connection
            attempts.append(f"{spec}: {_why(spec, exc)}")
            continue
        if out["error"] or out["plan"] is None:  # the reply could not be parsed
            attempts.append(f"{spec}: {out['error'] or 'no plan returned'}")
            continue
        return spec, out["plan"]
    raise AllModelsFailed(attempts)


def _analyze_real(transcript: str, meeting_date: str, tickets: List[dict], roster: List[str],
                  meeting_type: str = "standup") -> Dict:
    core, llm = _load_core()
    spec, plan = _extract_with_fallback(
        core, llm, transcript, tickets, roster, meeting_date, meeting_type)

    reasons: Dict[int, List[str]] = {}
    for index, problem in core.validate_plan(plan, transcript, tickets, roster):
        reasons.setdefault(index, []).append(problem)

    actions, problems = [], []
    for index, action in enumerate(plan.actions):
        data = action.model_dump(mode="json")
        if index in reasons:
            problems.append({"action": data, "reason": "; ".join(reasons[index])})
        else:
            actions.append(data)
    return {"model": spec, "actions": actions, "problems": problems}


def analyze(transcript: str, meeting_date: str, tickets: List[dict], roster: List[str],
            meeting_type: str = "standup") -> Dict:
    """Returns {"model": str, "actions": [dict], "problems": [{"action": dict, "reason": str}]}."""
    if os.getenv("AI_MODE", "mock").lower() == "real":
        return _analyze_real(transcript, meeting_date, tickets, roster, meeting_type=meeting_type)
    return {**generate_mock_plan(transcript, tickets), "problems": []}
