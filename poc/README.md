# Jira Copilot: midsem proof of concept

A Streamlit demo of the core idea: meeting notes go in, the AI proposes Jira changes, code checks them, a person approves, and approved changes go to Jira. Not the MVP: the real app (React + FastAPI) is described in `docs/Jira_Copilot_PRD.pdf`. This folder lives on its own branch and does not go to `main`.

## Run

```powershell
cd poc
..\.venv\Scripts\streamlit run app.py
```

Needs `GROQ_API_KEY` in the repo-root `.env`. For live Jira you also need `spikes/pm39_jira_mcp/.env` (TEST project only) and `uv` installed, because the app starts `mcp-atlassian` with `uvx`.

## Demo script

1. **Sample mode (Live Jira off).** Pick "Standup with done, started, review and blocked updates" and press **Propose actions**. You get status moves and a blocker, each with its quote from the notes. Anything that fails a check shows under "Dropped by checks".
2. **Live mode (Live Jira on).** The open TEST tickets load from Jira. Paste notes that mention those tickets, propose the actions, untick any you don't want, then press **Apply**. Each result is read back from Jira.
