from fastapi import FastAPI

app = FastAPI(
    title="Jira Board Copilot",
    description="Backend API for AI-powered Jira task management",
    version="1.0.0",
)


@app.get("/")
def home():
    return {"message": "Jira Board Copilot Backend is running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}