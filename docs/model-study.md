# Model study: which LLM should power the copilot? (PM-63, PM-68)

Status: done, 31 Oct 2026. The pass criteria and decision rules below were written before any model was run and were not changed afterwards.

**Answer:** only one model passes, `qwen/qwen3.8-27b` on Groq's free tier. No laptop model comes close on standups (best 28% against an 80% bar). Under decision rule 2, the Groq model becomes the main model, `qwen2.5:7b-instruct` is the laptop fallback, and next week we fine-tune `qwen2.5:7b` on Kaggle with training data labeled by the Groq model.

## Why

In PM-42, `qwen2.5:7b` found every task in our planning notes but failed on standups and sometimes invented ticket keys. This study checks whether another model fixes that, and decides whether we need to fine-tune one. The copilot must still be able to run on a team laptop (RTX 3060, 6 GB GPU).

## Pass criteria (fixed before the runs)

| Measure | Bar |
| --- | --- |
| Planning recall (expected actions found in planning meetings) | ≥ 95% |
| Standup recall (expected actions found in standups) | ≥ 80% |
| Invented ticket keys | 0 |
| Unparseable replies | ≤ 5% |
| Average time per meeting | ≤ 30 s |
| Errors (failed calls after retries) | 0 |

## Decision rules (fixed before the runs)

1. A laptop model passes: use the best laptop model; a cloud model is optional.
2. Only cloud models pass: the best cloud model is the main model, the best laptop model the fallback, and next week we fine-tune that laptop model on Kaggle (QLoRA) with examples labeled by the best cloud model.
3. Nothing passes: build the Match and Build steps in code before trying more models.

## Method

- Same prompt for every model (`prompts/transcript_to_actions_v1.yaml`), temperature 0, JSON forced in each provider's strictest working mode.
- 8 meetings in `evals/data/meetings/`: 2 real summaries and 6 synthetic meetings (3 planning, 5 standup, 29 expected actions).
- 3 runs per model (2 for OpenRouter), scored with the PM-42 scorer plus `validate_plan`.
- The top cloud models and the laptop fallback then ran the PM-39 Jira tool-calling test against the TEST space (prompt v2, 2 runs each).

Commands, settings and raw replies: `evals/benchmark_models.py`, `evals/models.yaml`, `evals/results/benchmark/`.

## Results

All 15 models that ran, best first ([full table and per-meeting scores](../evals/results/benchmark/2026-10-31_all.md)):

| Model | Runs on | Planning | Standup | Invented keys | Avg s | Errors | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- |
| qwen3.8-27b (preview) | Groq | 100% | 94% | 0 | 1.0 | 0 | **yes** |
| gemini-3.1-flash-lite | Gemini | 100% | 100% | 0 | 1.7 | 1 | no (1 timeout) |
| gpt-oss-120b | Groq | 82% | 96% | 0 | 2.8 | 0 | no |
| gpt-oss-20b | Groq | 100% | 77% | 0 | 1.9 | 2 | no |
| nemotron-3.5-super-vl | OpenRouter | 100% | 50% | 0 | 25.7 | 0 | no |
| gemma3:4b-it | Laptop | 82% | 28% | 0 | 11.9 | 0 | no |
| llama3.1:8b-instruct | Laptop | 36% | 28% | 0 | 25.3 | 0 | no |
| mistral:7b-instruct | Laptop | 73% | 26% | 32 | 35.7 | 0 | no |
| llama3.1:8b-text (base) | Laptop | 0% | 19% | 53 | 22.7 | 0 | no |
| qwen2.5:7b-instruct | Laptop | 91% | 17% | 0 | 12.2 | 0 | no |
| qwen3:8b | Laptop | 64% | 17% | 2 | 28.5 | 0 | no |
| phi4-mini | Laptop | 27% | 15% | 0 | 11.4 | 0 | no |
| dots-3-note-preview | OpenRouter | 64% | 11% | 0 | 57.0 | 0 | no |

Not measured: `gemini-3.8-flash` and `gemini-3.5-flash` answered too slowly (up to 210 s), then hit the free daily quota on the rerun. Not available to our free account: Groq's Llama models and `gemini-2.5-flash`. Gemma 4 on the Gemini API returned HTTP 500 on every call.

What the numbers say:

- Standups separate cloud from laptop. The top cloud models find 94–100% of standup actions; the best laptop model finds 28%. Planning meetings are easier: several laptop models reach 80–90%.
- Instruction tuning is what stops invented keys. The base `llama3.1:8b-text` invented 53 keys; the same model with instruction tuning invented none.
- Forced schemas can hurt. Groq's strict mode made `qwen3.8-27b` return an empty list in 0.2 s; JSON mode with the schema in the prompt works. Settings matter as much as the model.
- Free tiers are uneven. Groq was fast and steady. Gemini's larger models were overloaded and ran out of daily quota after a few dozen calls. OpenRouter's free models were often rate-limited upstream.

## Tool-calling results

PM-39 test (create, rename, move to Done, find by search), prompt v2, 2 runs each:

| Model | Passed | Notes |
| --- | --- | --- |
| qwen3.8-27b (Groq) | 8/8 | Wrote valid JQL; fixed a failed create call and retried. Replies sometimes end with a stray `</think>` tag, which the backend should strip. |
| gpt-oss-120b (Groq) | 8/8 | Fastest, 2–5 s per step. |
| gemini-3.1-flash-lite | 8/8 | Two steps took about 140 s while Gemini was overloaded. |
| qwen2.5:7b (laptop) | 6/8 | Search fails, as in PM-39. |

## Decision

Rule 2 applies: only a cloud model passes.

- **Main model:** `qwen/qwen3.8-27b` on Groq, JSON mode. It passes every bar, fails no validation check, averages 1 s and passes the Jira tool test 8/8.
- **Cloud backup:** it is a preview model and can be withdrawn at short notice, so `openai/gpt-oss-120b` (production, standup 96%, tool test 8/8) is the backup. Its planning recall (82%) needs work.
- **Laptop fallback:** `qwen2.5:7b-instruct`. It is the best laptop model at planning (91%), invents no keys and supports tool calling. `gemma3:4b-it` scores higher on standups but has no tool calling in Ollama.
- **Next week (fine-tuning):** fine-tune `qwen2.5:7b` with QLoRA on Kaggle's free GPUs. Training data: new synthetic meetings labeled by `qwen3.8-27b`. Our 8 meetings stay a held-out test set and are never trained on. The target is the same pass bar, on the laptop.

## Limitations

- 6 of the 8 meetings are synthetic. Real standup transcripts, for example from OpenWhispr, would make this stronger.
- One day of measurements. Free-tier limits and preview models change without notice.
- 3 runs per model and a keyword-based scorer: small differences (a few points) are noise.
- Laptop speed was measured on one machine (RTX 3060 6 GB).
