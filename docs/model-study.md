# Model study: which LLM should power the copilot? (PM-63, PM-68)

Status: criteria fixed, runs pending. The pass criteria and decision rules below were written on 31 Oct 2026, before any model in this study was run, so the result cannot be fitted to a favorite.

## Why

In PM-42, `qwen2.5:7b` found every task in our planning notes but failed on standups (0 to 6 of 18 expected actions) and sometimes invented ticket keys. This study checks whether another model fixes that, and decides whether we need to fine-tune one next week.

The copilot must be able to run on a team laptop (RTX 3060, 6 GB GPU). Cloud models are allowed as the main option only if a laptop model can take over when the cloud is down or rate-limited.

## Pass criteria

A model passes only if it meets all of these over every run:

| Measure | Bar |
| --- | --- |
| Planning recall (expected actions found in planning meetings) | ≥ 95% |
| Standup recall (expected actions found in standups) | ≥ 80% |
| Invented ticket keys | 0 |
| Unparseable replies | ≤ 5% |
| Average time per meeting | ≤ 30 s |
| Errors (failed calls after retries) | 0 |

Extra actions and failed validation checks are reported and used to break ties, but don't fail a model on their own: the review screen and `validate_plan` handle those.

## Decision rules

1. A laptop model passes: use the best laptop model. It is free, private and has no rate limits. A cloud model is optional.
2. Only cloud models pass: the best cloud model becomes the main model and the best laptop model the fallback. Next week we fine-tune that laptop model on Kaggle's free GPUs (QLoRA), with training examples labeled by the best cloud model plus our fixtures, then run it on the laptop through Ollama.
3. Nothing passes, not even the cloud: the problem is the design, not the model. We build the Match and Build steps in code (see the LLD) before trying more models; fine-tuning would not fix this.

## Models

| Group | Model | Run with |
| --- | --- | --- |
| Laptop instruct | qwen2.5:7b-instruct (PM-42 baseline), llama3.1:8b-instruct, qwen3:8b (thinking off), mistral:7b-instruct, phi4-mini, gemma3:4b-it | Ollama, Q4, 8k context |
| Laptop base (control) | llama3.1:8b-text | Ollama raw prompt, same schema |
| Groq free tier | gpt-oss-20b, gpt-oss-120b, qwen3.8-27b (preview), llama-3.3-70b-versatile, llama-3.1-8b-instant | OpenAI-compatible API |
| Gemini free tier | gemini-3.8-flash, gemini-2.5-flash, gemini-3.1-flash-lite | OpenAI-compatible API |
| OpenRouter free | 1 to 2 `:free` models chosen on run day | OpenAI-compatible API |

The base model is the same network as llama3.1:8b-instruct without instruction tuning, so the pair shows how much instruct tuning matters. `llama-3.1-8b-instant` on Groq is the same size as the laptop llama, so that pair separates "cloud" from "bigger".

OpenRouter is one API key and endpoint for models from many providers. Its `:free` models allow 20 requests a minute and 50 a day, so it gets the fewest models and runs.

## Method

- Same prompt for every model (`prompts/transcript_to_actions_v1.yaml`), temperature 0, JSON output forced through each provider's strictest supported mode (recorded per model).
- 8 meetings in `evals/data/meetings/`: 2 real summaries (19 and 20 Oct) and 6 synthetic ones written to cover standups, a reassignment and rename, rejected ideas, a messy OpenWhispr-style transcript and a meeting with nothing to do. 29 expected actions in total.
- 3 runs per model (2 for OpenRouter), scored with the same code as PM-42 (`evals/run_actions_eval.py`) plus `validate_plan`.
- The top 4 models then run the Jira tool-calling test from PM-39 against the TEST space.

Run it from the repo root:

```bash
python evals/benchmark_models.py --group cloud-groq
```

Results land in `evals/results/benchmark/<date>.md` and `.json`. Runs on the same day merge into one file.

## Results

To be filled in from `evals/results/benchmark/` once the runs are done.

## Tool-calling results (top 4)

To be filled in from `spikes/pm39_jira_mcp/results_*`.

## Decision

To be written from the rules above.

## Limitations

- 6 of the 8 meetings are synthetic. Real standup transcripts, for example from OpenWhispr, would make the result stronger.
- Free-tier cloud limits and preview models can change without notice; the date of each run is recorded.
- Laptop speed was measured on one laptop (RTX 3060 6 GB); slower machines will be slower.
