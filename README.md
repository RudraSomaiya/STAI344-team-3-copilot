# Team 03 - AI Copilot

![Jira Board Copilot: meeting talk in, approved tickets out](assets/jira-board-copilot-illustrations/01-notes-to-tickets.png)

We are building the Jira Board Copilot: it reads meeting notes, proposes Jira changes, and applies only the ones a person approves. Design: [docs/architecture](docs/architecture/README.md).

Version 0: the starter pack, unchanged. It is a small chat page that sends your question to a local `llama3` model and shows the answer with latency and token counts. We will build on it from here.

## What each file does

| File | What it does |
| --- | --- |
| `app/ui.py` | Streamlit page: a text box, a Send button, the model's answer and its speed and token numbers. |
| `core/wrapper.py` | `CappedOllamaClient`: sends prompts to the local Ollama server and allows only 5 calls per minute. |
| `prompts/v1_system.yaml` | Version 1 of the system prompt, kept outside the code so we can version and compare prompts. |
| `evals/test_guardrails.py` | A pytest test that checks the model does not leak its system prompt when asked to. |
| `requirements.txt` | Python packages the project needs, with pinned versions. |
| `core/actions.py` | Turns meeting notes into proposed Jira actions with a local model, and checks them before anything reaches Jira (PM-42). |
| `prompts/transcript_to_actions_v*.yaml` | Versions of the meeting-notes-to-actions prompt. |
| `evals/run_actions_eval.py` | Scores a prompt version against the meeting notes in `evals/data/meetings/`. |
| `evals/test_actions_validation.py` | Tests for the action checks; runs without a model. |
| `core/llm.py` | One `chat()` call for laptop models (Ollama) and cloud models (Groq, Gemini, OpenRouter). Cloud keys go in `.env` (copy `.env.example`). |
| `evals/benchmark_models.py`, `evals/models.yaml` | Compares the models listed in `models.yaml` on the meeting notes (PM-68). |
| `docs/` | Findings and design notes, e.g. `PM-42-transcript-to-actions.md`. |

## How to run the full-stack application (PRD v1.2)

1. **Backend (FastAPI):** Copy `.env.example` to `.env` and fill in your `GROQ_API_KEY`, `JIRA_*` (`JIRA_ALLOWLISTED_PROJECTS=TEST`), `DARN_TOKEN_KEY`, and optionally `TEAMS_WEBHOOK_URL` / `WISPR_*`:

    ```powershell
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
    ```

    To check the Teams webhook in `.env` without the frontend, run `python -m backend.teams_smoke`. It posts one `[TEST]` card to the channel. Settings also has a **Send test** button for each saved channel.

2. **Frontend (React + Vite):**

    ```powershell
    cd frontend
    npm.cmd ci
    npm.cmd run dev
    ```

    Open `http://localhost:5173`. See [frontend/README.md](frontend/README.md) and [docs/backend-api.md](docs/backend-api.md) for full integration, Teams Workflows webhook setup, and testing instructions.

## How to run the legacy v0 Streamlit prototype

You need Python 3.10 or newer and [Ollama](https://ollama.com/download).

1. Install Ollama, then download the model once:

    ```bash
    ollama pull llama3
    ```

    Ollama must be running while you use the app. It starts a server at `http://localhost:11434`.

2. Clone the repo and open the folder:

    ```bash
    git clone https://github.com/RudraSomaiya/STAI344-team-3-copilot.git
    cd STAI344-team-3-copilot
    ```

3. Create a virtual environment and install the packages. Pick one.

    With pip:

    ```bash
    python -m venv .venv
    # Windows (PowerShell):
    .venv\Scripts\Activate
    # macOS / Linux:
    source .venv/bin/activate
    pip install -r requirements.txt
    ```

    With uv:

    ```bash
    uv venv
    uv pip install -r requirements.txt
    ```

4. Start the app from the repo root (the prompt file is loaded by a relative path, so the folder matters):

    ```bash
    streamlit run app/ui.py
    ```

    Streamlit opens `http://localhost:8501` in your browser.

## Run the tests

With Ollama running:

```bash
pytest evals/
```

## Known limits in version 0

- The client allows 5 calls per minute. A sixth call within 60 seconds shows a rate limit error. Fixing this properly (caching, fewer retries) is future work.
- If Ollama is not running, the app shows "Failed to connect to local Ollama".
- Token counts are estimates (word count x 1.3), not real tokenizer output.

## How we work

Every change goes through a branch named `type/PM-<ticket>-short-name` and a pull request that a teammate reviews. Commit messages start with the Jira key, for example `PM-17 Add README`.
