# PM-39: Jira MCP tool-calling test

Checks whether a local instruct model can drive Jira through an MCP server: create a ticket, rename it, move it to Done, and find it again with JQL. Each step is verified by reading the ticket back from Jira, not by trusting the model's reply.

## Setup

- Model: `qwen2.5:7b` on Ollama (fits a 6 GB GPU; swap with `OLLAMA_MODEL`).
- MCP server: [`mcp-atlassian`](https://github.com/sooperset/mcp-atlassian), started automatically with `uvx`. It logs in with an Atlassian API token.
- The model only sees six tools: search, get, create, update, get transitions, transition. Nothing can delete.
- A guard in `run_test.py` refuses any write outside `JIRA_TEST_PROJECT`, so the graded board cannot be touched.

## Run it

1. Pull the model once: `ollama pull qwen2.5:7b`
2. Install the packages into the repo's venv: `uv pip install -r spikes/pm39_jira_mcp/requirements.txt` (or `pip install -r ...`).
3. Copy `.env.example` to `.env` in this folder and fill it in. Use a test project key, never `PM`.
4. From the repo root, with Ollama running:

    ```bash
    python spikes/pm39_jira_mcp/run_test.py --runs 3
    ```

Results print to the terminal and are saved to `results_v1.md` (or `results_v2.md` with `--prompt v2`) in this folder.

## Results (21 Oct 2026)

Three runs per system prompt on `qwen2.5:7b`, test project `TEST`. Full tables: [`results_v1.md`](results_v1.md), [`results_v2.md`](results_v2.md).

| Scenario | Prompt v1 | Prompt v2 | Avg. seconds |
| --- | --- | --- | --- |
| Create a ticket | 3/3 | 3/3 | 5.6 |
| Rename it | 3/3 | 3/3 | 4.6 |
| Move it to Done (get transitions, then transition) | 3/3 | 3/3 | 6.2 |
| Find it by search, without being given the key | 0/3 | 0/3 | 5.7 |
| Answers containing an invented issue key | 1 (`TEST-123`) | 0 | |

What this tells us:

- Tool calling works. When the model is given an issue key, it picks the right tool and fills the arguments correctly every time, including the two-step transition. That covers most of what the copilot does after a standup.
- The model cannot write JQL reliably. It treated the project key as a field (`TEST ~ "..."`), so queries either errored or matched nothing. The search tool itself is fine: a hand-written `project = TEST AND summary ~ "login and signup page"` finds the tickets at once.
- After a failed search, prompt v1 once answered with a key that does not exist (`TEST-123`), and once with a placeholder (`PM-39-XXXX`). Prompt v2 adds "fix the call and retry" and "never state a key no tool returned"; it invented nothing in 3 runs. Three runs is a small sample, but the direction is clear.
- Speed: about 2.5 s per model call once warm, 5 to 6 s per scenario. The first call after loading takes about 60 s. With Ollama's default 32k context the model needs 6.8 GB and spills to the CPU on a 6 GB GPU, so the harness uses an 8k context.

Recommendations for the AI/ML design:

1. Don't let the model write raw JQL. Give it a structured search tool (text, status, assignee) and build the JQL in our code.
2. Every write is checked by reading the ticket back, and every issue key in the model's reply must come from a tool result. Both checks are cheap and caught real problems here.
3. Keep the project guard and the tool allowlist. The model only needs about six tools.

## Files

| File | What it does |
| --- | --- |
| `run_test.py` | Starts the MCP server, runs the four scenarios through the model, verifies them, writes `results_<prompt>.md`. Pick the prompt with `--prompt v1` or `--prompt v2`. |
| `.env.example` | The settings to copy into `.env`. |
| `requirements.txt` | Extra packages for this spike. |
| `results_v1.md`, `results_v2.md` | Output of the runs above, one file per system prompt. |
