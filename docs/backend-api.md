# Backend API

FastAPI backend for Jira Copilot (PRD sections 5 and 9). A person submits meeting notes, the AI
proposes Jira actions, the person edits, approves or rejects each one, and only approved actions are
written to Jira, each confirmed by reading the ticket back.

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install fastapi uvicorn httpx mcp pytest-asyncio
uvicorn backend.main:app --reload
```

Swagger UI: http://127.0.0.1:8000/docs. Copy `.env.example` to `.env` for keys. `.env` is git-ignored.

## Settings

Set them in `.env` or in the shell (PowerShell: `$env:AI_MODE="real"`). With nothing set, the API
runs fully offline with a mock AI and two fake tickets.

| Variable | Meaning | Default |
|---|---|---|
| `AI_MODE` | `real` asks the real models in `core/llm.py`; anything else uses the mock | mock |
| `AI_MODELS` | Model chain, first is tried first | `groq:qwen/qwen3.8-27b`, `groq:openai/gpt-oss-120b`, `ollama:qwen2.5:7b` |
| `AI_PROMPT_VERSION` | Prompt file `prompts/transcript_to_actions_<version>.yaml` | `v5` |
| `CORS_ORIGINS` | Allowed browser origins (comma-separated) | `http://localhost:5173` |
| `JIRA_MODE` | `real` reads open tickets from Jira and enables the apply endpoint | off |
| `DARN_DB_PATH` | SQLite file | `data/darn.db` (git-ignored) |
| `DARN_TOKEN_KEY` | Fernet key for Wispr/Teams OAuth tokens at rest | local key file if unset |
| `MS_CLIENT_ID`, `MS_TENANT_ID`, `MS_CLIENT_SECRET`, `MS_REDIRECT_URI` | Microsoft Teams OAuth (see `.env.example`) | |
| `GROQ_API_KEY` | Needed for the two Groq models | |
| `JIRA_URL`, `JIRA_USERNAME`, `JIRA_API_TOKEN` | Jira connection (see `.env.example`) | |
| `JIRA_ALLOWLISTED_PROJECTS` | Projects the API may use and write to | `TEST` |

The roster and the project allowlist come from `backend/jira/config.py`.

## How a meeting is processed

1. `POST /api/v1/meetings` stores the notes in SQLite and answers 202 at once.
2. In the background: open tickets are read, then the model chain runs. If a model is rate limited,
   fails, times out, has no key or returns unparseable output, the next one is tried. The meeting
   records which model produced the plan.
3. Rudra's `validate_plan` checks every action. The backend checks again (ticket exists, assignee on
   the roster, status really changes, no duplicate). Rejected actions are stored with their reason
   and listed under `problems`.
4. If every model fails, the meeting is `failed` and nothing reaches Jira.

## Endpoints

Ids are text: `meet_...` for meetings and `act_...` for actions.

| Method and route | What it does |
|---|---|
| `GET /health` | The API is running |
| `GET /api/v1/projects` | Projects the user may choose |
| `POST /api/v1/meetings` | Submit title, meeting_date, project_key, transcript (up to 15,000 characters), optional `meeting_type` / `source` / `source_note_id`. Prompt-injection notes are rejected with 422 before any AI call. Returns 202 and a meeting_id |
| `POST /api/v1/meetings/{id}/retry` | Run a failed meeting again (409 unless it failed) |
| `GET /api/v1/meetings` | History of meetings, newest first |
| `GET /api/v1/meetings/{id}` | Status (`processing`, `ready`, `applied`, `failed`), model used, actions, problems, results, and `teams_posts`. `message` says so when nothing actionable was found |
| `GET /api/v1/meetings/{id}/teams-post` | Prior Teams posts for History/Results reload |
| `PATCH /api/v1/actions/{id}` | Edit an action before approval. Editing an approved action clears the approval |
| `POST /api/v1/actions/{id}/approve` | Approve a pending action |
| `POST /api/v1/actions/{id}/reject` | Reject a pending or approved action |
| `POST /api/v1/meetings/{id}/apply` | Write every approved action to Jira (needs `JIRA_MODE=real`). Returns one result per action. A second call returns the stored results and runs nothing again |
| `GET /api/v1/integrations` | Top-level `wispr_flow` + `microsoft_teams` status objects, plus `project_teams_defaults` |
| `POST /api/v1/teams/connect` | Start Teams OAuth; returns `{authorization_url, state}` (Wispr-style) |
| `POST /api/v1/teams/disconnect` | Disconnect Teams; returns `{disconnected, message}` |
| `GET /api/v1/integrations/teams/connect` | Legacy connect route (`authorize_url` only); prefer `POST /teams/connect` |
| `GET /api/v1/integrations/teams/callback` | OAuth callback; stores encrypted tokens and redirects to the frontend |
| `DELETE /api/v1/integrations/teams` | Legacy disconnect; prefer `POST /teams/disconnect` |
| `GET /api/v1/teams/teams` | List joined Teams (`id`, `display_name`) |
| `GET /api/v1/teams/{team_id}/channels` | List channels (`id`, `display_name`) |
| `PUT /api/v1/projects/{key}/teams-channel` | Save the default Teams channel for a project |
| `POST /api/v1/meetings/{id}/teams-post` | Post meeting minutes to Teams (defaults to unchanged transcript). Replay returns the stored `web_url` and does not double-post |

## Errors

```json
{"error": {"code": "NOT_FOUND", "message": "Meeting not found", "details": [], "request_id": "..."}}
```

Codes: `BAD_REQUEST` 400, `ACTION_NOT_APPROVED` 400, `NOT_FOUND` 404, `INVALID_STATE` 409,
`VALIDATION_ERROR` 422, `JIRA_NOT_CONFIGURED` 503, `DEPENDENCY_ERROR` 503, `INTERNAL_ERROR` 500.
The same id is sent in the `X-Request-ID` header. Logs hold routes, timings and outcomes, never the
notes or credentials.

## Tests and checks

```bash
python -m pytest tests -q          # offline: no model, no Jira, a temporary database per test
python -m backend.verify_ai        # Rudra's validation code works with the backend
python -m backend.verify_ai --live # also asks the real model chain
python -m backend.verify_ai --jira # also reads open tickets from Jira
```

## Known limits

- The list of open tickets a meeting was analysed against is kept in memory. After a restart it is
  read from Jira again the first time an action of that meeting is edited.
- An action rejected by the checks cannot be edited and approved afterwards.
