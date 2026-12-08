from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.errors import register_error_handling
from backend.jira.pool import shutdown_jira_mcp_pool
from backend.routes.actions import router as actions_router
from backend.routes.apply import router as apply_router
from backend.routes.meetings import router as meetings_router
from backend.routes.projects import router as projects_router
from backend.routes.wispr import router as wispr_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage server-wide resources cleanly, closing persistent MCP subprocesses on exit."""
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

register_error_handling(app)

app.include_router(projects_router, prefix="/api/v1")
app.include_router(meetings_router, prefix="/api/v1")
app.include_router(actions_router, prefix="/api/v1")
app.include_router(apply_router, prefix="/api/v1")
app.include_router(wispr_router, prefix="/api/v1")


@app.get("/")
def home():
    return {"message": "Jira Board Copilot Backend is running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}
