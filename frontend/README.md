# Jira Copilot — Frontend (PRD v1.1)

React + TypeScript + Vite frontend for **Jira Copilot** (STAI344 Software and AI Project Management, Team 03 DARN).

## Setup Instructions

```powershell
cd frontend
npm.cmd ci
```

> **Windows PowerShell note:** Use `npm.cmd` instead of `npm` if PowerShell execution policy blocks `npm.ps1`.

## Environment Configuration

Copy `.env.example` to `.env.local` in `frontend/`:

```env
# Base URL of the FastAPI backend
VITE_API_BASE_URL=http://127.0.0.1:8000

# Development-only toggle for isolated mock mode ('true' | 'false')
# Production builds ALWAYS use the real backend regardless of this flag.
VITE_USE_MOCK_API=false
```

### Mock vs. Real API Mode

- **Real API Mode (`VITE_USE_MOCK_API=false` or production build):** All requests go through `src/services/realAnalysisService.ts` and `src/services/apiClient.ts` to the FastAPI backend (`VITE_API_BASE_URL`). Never silently falls back to mock data.
- **Mock Mode (`VITE_USE_MOCK_API=true` in `vite` dev mode only):** Uses `src/services/mockAnalysisService.ts` in-memory fixtures for isolated frontend development and UI testing. Confidential transcripts and evidence are never persisted to `localStorage` or `sessionStorage`.

## Running the Frontend

```powershell
cd frontend
npm.cmd run dev
```

To run against the FastAPI backend locally, start the backend from the repository root:

```powershell
uvicorn backend.main:app --reload --port 8000
```

## Lint and Production Build

```powershell
cd frontend
npm.cmd run lint
npm.cmd run build
```

## Integration Prerequisites

- **Jira:** Configured server-side in `.env` via `mcp-atlassian` (allowlisted projects & team roster).
- **Wispr Flow Notetaker:** Connect in **Settings → Connections** (or from **New Analysis → Import from Wispr Flow**). Both **Notetaker** and **Cloud Sync** must be enabled in the user's Wispr Flow account.
- **Microsoft Teams:** Requires a **work or school Microsoft account** with delegated `ChannelMessage.Send` and team/channel read permissions.

## Known Backend Dependencies (Contract Gaps on `origin/main`)

The frontend integrates with all currently implemented FastAPI routes (`/health`, `/api/v1/projects`, `/api/v1/meetings`, `/api/v1/meetings/{id}`, `/api/v1/actions/{id}`, `/api/v1/actions/{id}/approve`, `/api/v1/actions/{id}/reject`, `/api/v1/meetings/{id}/apply`, `/api/v1/wispr/*`).

The following PRD v1.1 backend endpoints/fields are not yet exposed on `origin/main` and are surfaced cleanly as unavailable/backend-blocked in real API mode:
1. `POST /api/v1/meetings` & `GET /api/v1/meetings/{id}`: `meeting_type`, `source`, `source_note_id`, `transcript`, and `teams_post` fields in Pydantic schemas (`backend/schemas/meeting.py`).
2. `GET /api/v1/integrations`: combined Wispr Flow, Microsoft Teams, and project default channel overview.
3. Microsoft Teams routes: `POST /api/v1/teams/connect`, `POST /api/v1/teams/disconnect`, `GET /api/v1/teams/teams`, `GET /api/v1/teams/{team_id}/channels`, `PUT /api/v1/projects/{key}/teams-channel`, `POST /api/v1/meetings/{id}/teams-post`.
4. Constrained editing lookups: `GET /api/v1/projects/{key}/roster` and `GET /api/v1/meetings/{id}/tickets` (open tickets snapshot).
5. Failed-analysis retry (`POST /api/v1/meetings/{id}/retry`) and recovery/editing of rejected `problems`.
6. Zero-approved-actions / all-rejected completion state (`POST /api/v1/meetings/{id}/apply` currently returns `400 ACTION_NOT_APPROVED`).
