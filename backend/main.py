"""FastAPI Backend Application for Jira Board Copilot (PRD §9.3)."""

from fastapi import FastAPI
from backend.routes import apply_router

app = FastAPI(
    title="Jira Board Copilot",
    description="Backend API for AI-powered Jira task management",
    version="1.0.0",
)

# Include execution route handler (PRD §9.3 & §9.4)
app.include_router(apply_router, prefix="/api/v1")


@app.get("/")
def home():
    return {"message": "Jira Board Copilot Backend is running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}
