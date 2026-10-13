# Team 03 - AI Copilot

Version 0: the starter pack, unchanged. It is a small chat page that sends your question to a local `llama3` model and shows the answer with latency and token counts. We will build on it from here.

## What each file does

| File | What it does |
| --- | --- |
| `app/ui.py` | Streamlit page: a text box, a Send button, the model's answer and its speed and token numbers. |
| `core/wrapper.py` | `CappedOllamaClient`: sends prompts to the local Ollama server and allows only 5 calls per minute. |
| `prompts/v1_system.yaml` | Version 1 of the system prompt, kept outside the code so we can version and compare prompts. |
| `evals/test_guardrails.py` | A pytest test that checks the model does not leak its system prompt when asked to. |
| `requirements.txt` | Python packages the project needs, with pinned versions. |

## How to run it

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
