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
| `DARN_TOKEN_KEY` | Fernet key for Wispr OAuth tokens & Teams webhook URLs at rest | local key file if unset |
| `TEAMS_WEBHOOK_URL`, `TEAMS_TEAM_NAME`, `TEAMS_CHANNEL_NAME` | Optional startup seed for Teams Workflows webhook channel (PRD v1.2) | `DARN` / `Minutes of Meetings` |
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
| `GET /api/v1/projects/{key}/roster` | Constrained team roster for an allowlisted project |
| `POST /api/v1/meetings` | Submit title, meeting_date, project_key, transcript (up to 15,000 characters), optional `meeting_type` / `source` / `source_note_id`. Prompt-injection notes are rejected with 422 before any AI call. Returns 202 and a meeting_id |
| `POST /api/v1/meetings/{id}/retry` | Run a failed meeting again (409 unless it failed) |
| `GET /api/v1/meetings` | History of meetings, newest first |
| `GET /api/v1/meetings/{id}` | Status (`processing`, `ready`, `applied`, `failed`), model used, actions, problems, results, and `teams_posts`. `message` says so when nothing actionable was found |
| `GET /api/v1/meetings/{id}/tickets` | Eligible open Jira tickets from the meeting snapshot for constrained editing |
| `GET /api/v1/meetings/{id}/teams-post` | Prior Teams posts for History/Results reload |
| `PATCH /api/v1/actions/{id}` | Edit an action before approval. Editing an approved action clears the approval |
| `POST /api/v1/actions/{id}/approve` | Approve a pending action |
| `POST /api/v1/actions/{id}/reject` | Reject a pending or approved action |
| `POST /api/v1/meetings/{id}/apply` | Write every approved action to Jira (needs `JIRA_MODE=real`). Returns one result per action. A second call returns the stored results and runs nothing again |
| `GET /api/v1/integrations` | Top-level `wispr_flow`, `microsoft_teams` (saved webhook channels count), `jira` status objects, plus `project_teams_defaults` |
| `POST /api/v1/teams/channels` | Validate and save a Teams Workflows webhook channel (URL encrypted at rest, never returned) |
| `GET /api/v1/teams/channels` | List saved Teams webhook channels (without webhook URLs) |
| `DELETE /api/v1/teams/channels/{channel_id}` | Remove a saved Teams webhook channel (past `teams_posts` history preserved) |
| `POST /api/v1/teams/channels/{channel_id}/test` | Send a small `[TEST] Jira Copilot connection check` card to check the webhook still works. Returns `{ok, channel_id, status, message_id}`; keeps no `teams_posts` record |
| `GET /api/v1/teams/teams` | List teams with saved webhook channels (`id`, `display_name`) |
| `GET /api/v1/teams/{team_id}/channels` | List saved channels for a team (`id`, `display_name`) |
| `PUT /api/v1/projects/{key}/teams-channel` | Save the default Teams channel for a project |
| `POST /api/v1/meetings/{id}/teams-post` | Post Adaptive Card v1.4 meeting minutes via Teams Workflows webhook (returns `x-ms-workflow-run-id`, handles `unconfirmed` timeout + per-channel idempotency). One atomic claim per meeting and channel, so two requests never both post; a post left in `sending` for over 2 minutes becomes `unconfirmed` and needs `confirm_retry: true` |
| `GET /api/v1/meetings/{id}/teams-preview` | Exact text of the card `teams-post` would send (`{meeting_id, text, shortened}`). Heading lines become bold; a card over 26,000 bytes is shortened at a line break with a note |

## Errors

```json
{"error": {"code": "NOT_FOUND", "message": "Meeting not found", "details": [], "request_id": "..."}}
```

Codes: `BAD_REQUEST` 400, `ACTION_NOT_APPROVED` 400, `NOT_FOUND` 404, `INVALID_STATE` 409,
`VALIDATION_ERROR` 422, `JIRA_NOT_CONFIGURED` 503, `DEPENDENCY_ERROR` 503, `INTERNAL_ERROR` 500.
Teams codes: `INVALID_WEBHOOK_URL` 400, `TEAMS_CHANNEL_NOT_FOUND` 404, `TEAMS_WEBHOOK_NOT_FOUND` 404,
`TEAMS_PERMISSION_DENIED` 403, `TEAMS_POST_IN_PROGRESS` 409, `TEAMS_POST_UNCONFIRMED` 409,
`TEAMS_RATE_LIMITED` 429 (`details` holds `retry_after` when Teams sends it), `TEAMS_CARD_REJECTED` 502,
`TEAMS_POST_FAILED` 502, `TEAMS_TIMEOUT` 504. No response or log line contains the webhook URL.
The same id is sent in the `X-Request-ID` header. Logs hold routes, timings and outcomes, never the
notes or credentials.

## Tests and checks

```bash
python -m pytest tests -q          # offline: no model, no Jira, a temporary database per test
python -m backend.verify_ai        # Rudra's validation code works with the backend
python -m backend.verify_ai --live # also asks the real model chain
python -m backend.verify_ai --jira # also reads open tickets from Jira
python -m backend.teams_smoke     # sends one [TEST] card to TEAMS_WEBHOOK_URL (prints the run ID, never the URL)
```

## Known limits

- The list of open tickets a meeting was analysed against is kept in memory. After a restart it is
  read from Jira again the first time an action of that meeting is edited.
- An action rejected by the checks cannot be edited and approved afterwards.
