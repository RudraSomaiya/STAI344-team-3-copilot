from contextlib import asynccontextmanager
import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.errors import register_error_handling
from backend.jira.pool import shutdown_jira_mcp_pool
from backend.services.teams_gateway import seed_teams_webhook_from_env
from backend.routes.actions import router as actions_router
from backend.routes.apply import router as apply_router
from backend.routes.integrations import router as integrations_router
from backend.routes.meetings import router as meetings_router
from backend.routes.projects import router as projects_router
from backend.routes.teams import router as teams_router
from backend.routes.wispr import router as wispr_router

load_dotenv()  # .env in the repo root (git-ignored): AI_MODE, JIRA_MODE and the keys


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage server-wide resources cleanly, closing persistent MCP subprocesses on exit."""
    seed_teams_webhook_from_env()
    try:
        yield
    finally:
        await shutdown_jira_mcp_pool()


app = FastAPI(
    title="Jira Board Copilot",
    description="Backend API for AI-powered Jira task management",
    version="1.0.0",
    lifespan=lifespan,
)

# Nishi's Vite frontend (PRD §13). Override with CORS_ORIGINS=comma,separated,list
_cors_origins = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handling(app)

app.include_router(projects_router, prefix="/api/v1")
app.include_router(meetings_router, prefix="/api/v1")
app.include_router(actions_router, prefix="/api/v1")
app.include_router(apply_router, prefix="/api/v1")
app.include_router(wispr_router, prefix="/api/v1")
app.include_router(integrations_router, prefix="/api/v1")
app.include_router(teams_router, prefix="/api/v1")


@app.get("/")
def home():
    return {"message": "Jira Board Copilot Backend is running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}
