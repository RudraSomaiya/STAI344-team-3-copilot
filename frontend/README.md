# Jira Copilot — Frontend (PRD v1.2)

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

## Running the Full-Stack App

1. Start the FastAPI backend from the repository root:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

2. Start the Vite frontend from `frontend/`:

```powershell
cd frontend
npm.cmd run dev
```

Open `http://localhost:5173`.

## Lint and Production Build

```powershell
cd frontend
npm.cmd run lint
npm.cmd run build
```

## Integration Prerequisites (PRD v1.2)

- **Jira:** Configured server-side in `.env` via `mcp-atlassian` (allowlisted projects & team roster).
- **Wispr Flow Notetaker:** Connect in **Settings → Connections** (or from **New Analysis → Import from Wispr Flow**). Both **Notetaker** and **Cloud Sync** must be enabled in the user's Wispr Flow account.
- **Microsoft Teams (Workflows Webhook):** Add a channel's Teams Workflows webhook URL (`https://*.powerplatform.com/...` or `https://*.logic.azure.com/...`) in **Settings → Teams channels** (or seed via `TEAMS_WEBHOOK_URL` in `.env`). Webhook URLs are encrypted server-side; Microsoft Graph OAuth sign-in is not required.

## Integrated Backend Endpoints

- Health & Projects: `GET /health`, `GET /api/v1/projects`, `GET /api/v1/projects/{key}/roster`
- Meetings & Lifecycle: `POST /api/v1/meetings`, `GET /api/v1/meetings`, `GET /api/v1/meetings/{id}`, `POST /api/v1/meetings/{id}/retry`, `GET /api/v1/meetings/{id}/tickets`, `POST /api/v1/meetings/{id}/apply`
- Actions: `PATCH /api/v1/actions/{id}`, `POST /api/v1/actions/{id}/approve`, `POST /api/v1/actions/{id}/reject`
- Wispr Flow: `GET /api/v1/wispr/status`, `POST /api/v1/wispr/connect`, `POST /api/v1/wispr/disconnect`, `GET /api/v1/wispr/notes`, `GET /api/v1/wispr/notes/{note_id}`
- Teams Workflows Webhook: `GET /api/v1/integrations`, `POST /api/v1/teams/channels`, `GET /api/v1/teams/channels`, `DELETE /api/v1/teams/channels/{channel_id}`, `GET /api/v1/teams/teams`, `GET /api/v1/teams/{team_id}/channels`, `PUT /api/v1/projects/{key}/teams-channel`, `POST /api/v1/meetings/{id}/teams-post`, `GET /api/v1/meetings/{id}/teams-post`
