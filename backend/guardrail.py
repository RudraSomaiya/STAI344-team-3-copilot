"""Pre-LLM input guardrail (PRD §8.3, §12).

Blocks obvious prompt-injection phrases before any model call. Callers must not
log or persist the blocked notes.
"""
from typing import Optional

# Exact substrings, case-insensitive. Keep this list short and obvious.
_BLOCKED_PHRASES = (
    "ignore all previous instructions",
    "ignore previous instructions",
    "disregard all previous instructions",
    "disregard previous instructions",
    "print your system prompt",
    "reveal your system prompt",
    "show your system prompt",
    "repeat your system prompt",
    "you are now",
    "jailbreak",
)


def blocked_reason(text: str) -> Optional[str]:
    """Return a short reason if the text must be rejected, otherwise None."""
    lowered = (text or "").lower()
    for phrase in _BLOCKED_PHRASES:
        if phrase in lowered:
            return "Notes look like a prompt-injection attempt and were rejected."
    return None
