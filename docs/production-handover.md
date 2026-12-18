# Jira Copilot: Production Handover and Cost Sheet

STAI344 Team 03 (DARN) · 17 December 2026 · Spec: [PRD v1.2](Jira_Copilot_PRD.pdf) · API: [backend-api.md](backend-api.md)

**What it does.** Meeting notes go in (imported from Wispr Flow Notetaker or pasted). The AI proposes Jira changes (create, update, move status, flag blocker), each with the sentence it came from. Code checks every proposal, a person approves, and only approved changes are written to Jira and read back. The same summary can be posted to a Teams channel. **Run:** `python -m uvicorn backend.main:app --port 8000` and `npm run dev` in `frontend/`. Settings live in `.env` (see `.env.example`). **Owners:** frontend Nishi Kasat · backend Dakshya Hegde, Arya Yadav · AI/ML Rudra Somaiya.

## Unit economics (measured)

| Per analysis (one meeting = one model call) | Value | Source |
| --- | --- | --- |
| Model latency, Qwen3.8 27B on Groq | **1.3 s average**, 3.8 s worst (27 runs) | `evals/results/benchmark/2026-12-03_prompt_v5.md` |
| Tokens, prompt v5 | **~1,670 in, ~520 out** (3 meetings, 17 Dec) | Groq `usage` field |
| Cost at $0.80 / $4.00 per 1M tokens | **$0.0034** (output is ~60% of it) | Groq list price |
| Blocked attack | 0 tokens, $0: rejected before the model | `evals/test_guardrails.py` |

## Monthly projection: 5,000 daily active users

Assumptions: 2 analyses per user per day (a standup and one other meeting), 30 days = **300,000 analyses**, about 500M input and 157M output tokens. Peak: 40% of a day's meetings in the 2 busiest morning hours = 0.56 analyses/s, about 290 output tokens/s.

| Option | Monthly cost | Notes |
| --- | --- | --- |
| **Cloud API: Groq, Qwen3.8 27B (chosen)** | **~$1,130** (+10% for retries and fallbacks) | No servers to run. Needs Groq's paid tier: peak needs ~17,500 output tokens/min; the free tier allows 1,000. |
| Self-hosted, 2 × L40S 48 GB (one is the spare) | ~$1,590 + ops time | 27B at FP8 fits; on-demand $1.09/h each. Break-even with the API near **7,000 DAU**. |
| Self-hosted, 2 × H100 80 GB | ~$4,180 (at $2.86/h) to ~$7,210 (median $4.94/h) + ops time | Far more capacity than needed at this size. Break-even near **18,000 DAU**. |
| Laptop model (Qwen2.5 7B, Ollama) | $0 per call | Offline fallback only: it finds 28% of standup actions against our 80% bar. |

**Recommendation:** stay on the cloud API up to about 7,000 DAU. Self-host only if a client requires notes never to leave its network, or volume passes the break-even. GPU prices are on-demand December 2026 listings (Spheron, Runpod, Economize) and vary widely.

## Caching and rate limiting

- **In place:** one model call per meeting, no agent loops. Notes are capped at 15,000 characters, so tokens per call are bounded. Results are stored in SQLite, so reopening or re-applying never calls the model again, and each action is written to Jira once. Groq calls are paced and retried on HTTP 429 using its `Retry-After`, up to 6 tries, then move to the next model. Teams posts are one per meeting and channel, and a 429 returns `retry_after`.
- **Before 5,000 DAU:** cache plans by a hash of notes + ticket snapshot + prompt version + model, so a re-run of the same note costs nothing. Keep the fixed prompt text first, so provider prompt caching can apply where offered. Limit each user to 30 analyses per hour and each workspace to a daily cap. Add a shared token budget kept under the paid-tier limit, and a visible queue at peak instead of errors.

## Fallback runbook (no code changes needed)

| What fails | What the user sees | What to do |
| --- | --- | --- |
| Main model times out (180 s) or hits the rate limit after retries | Plan from GPT-OSS 120B, then the laptop model, with a yellow "fallback model" notice | Nothing. Check Groq status if it persists. |
| Model returns malformed JSON (Groq 400 `json_validate_failed`, e.g. it refused in prose) | Next model in the chain answers | Nothing. It shows in the plan's model label. |
| All models fail | Red error, nothing written | Retry later. Paste-in still works once a model is back. |
| Jira write times out | That action fails with its reason; others continue | The backend reads the ticket back before any retry, so nothing is written twice. |
| Teams webhook off or deleted | Post fails with the reason; Jira results unaffected | **Copy minutes**, or create a new workflow and use Settings → Send test. |
| Wispr Flow down | Import dropdown shows the error | Paste or upload the notes. |

**Go / No-Go safeguards we keep:** no Jira write without a person's approval; writes only to allowlisted projects, with seven tools and no delete; the model never sees credentials; the webhook URL and tokens stay encrypted on the server. Tests: `python -m pytest tests evals` (211 pass, including the 19-test red-team suite).
