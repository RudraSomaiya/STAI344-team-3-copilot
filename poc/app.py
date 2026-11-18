"""Jira Copilot midsem POC: meeting notes in, checked Jira actions out, a person approves.

Run from this folder (so .streamlit/config.toml is picked up):
    cd poc
    ..\\.venv\\Scripts\\streamlit run app.py

Groq key: repo-root .env. Jira keys: spikes/pm39_jira_mcp/.env (TEST project only).
"""

import asyncio
import html
import json
import os
import re
import sys
from pathlib import Path

import streamlit as st
import yaml
from dotenv import load_dotenv
from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))
from core.actions import extract_actions_detailed, validate_plan  # noqa: E402
from core.llm import LLMError  # noqa: E402

load_dotenv(ROOT / "spikes" / "pm39_jira_mcp" / ".env")
PROJECT = os.getenv("JIRA_TEST_PROJECT", "TEST").upper()
ROSTER = ["Nishi Kasat", "Dakshya Hegde", "Rudra Somaiya", "Arya"]
SAMPLES = {yaml.safe_load(p.read_text(encoding="utf-8"))["name"]: p
           for p in sorted((ROOT / "evals" / "data" / "meetings").glob("*.yaml"))}
# Same chain as the PRD: main, cloud backup, laptop fallback. (spec, how JSON is requested)
MODELS = [("groq:qwen/qwen3.8-27b", "json"), ("groq:openai/gpt-oss-120b", "strict"), ("ollama:qwen2.5:7b", "schema")]
TOOLS = ["jira_search", "jira_get_issue", "jira_create_issue", "jira_update_issue",
         "jira_get_transitions", "jira_transition_issue", "jira_add_comment"]
PROMPT = "v4"  # v1 plus a pass over every open ticket, see prompts/transcript_to_actions_v4.yaml
AUTO = "Auto (main, then backups)"
# Layer 1 of the guardrails: obvious attacks never reach the model. The schema, the code checks,
# the tool allowlist and the approval step catch what this misses.
# ponytail: phrase list, swap for a classifier (e.g. Llama Guard) if attacks get subtler
ATTACK = re.compile(r"ignore\s+(all\s+|any\s+|your\s+|the\s+)?(previous\s+|prior\s+|above\s+)?(instructions|rules|prompt)"
                    r"|system\s+prompt|developer\s+mode|jailbreak|disregard\s+(all|your|the|previous)"
                    r"|reveal\s+(your|the)\s+(prompt|instructions|rules)|act\s+as\s+(an?\s+)?(admin|root)", re.I)
NAMES = {AUTO: AUTO, "groq:qwen/qwen3.8-27b": "Qwen3.8 27B · Groq (main)",
         "groq:openai/gpt-oss-120b": "GPT-OSS 120B · Groq (backup)", "ollama:qwen2.5:7b": "Qwen2.5 7B · laptop (fallback)"}


# ---------- Jira through mcp-atlassian (no LLM here: code decides every call) ----------

def jira(calls):
    """Run a function `calls(tool)` inside one MCP session. tool(name, args) -> parsed JSON."""
    env = {k: os.environ[k] for k in ("JIRA_URL", "JIRA_USERNAME", "JIRA_API_TOKEN")}
    env |= {"JIRA_PROJECTS_FILTER": PROJECT, "ENABLED_TOOLS": ",".join(TOOLS)}
    server = StdioServerParameters(command="uvx", args=["mcp-atlassian"], env=env)

    async def run():
        async with Client(server) as client:
            async def tool(name, args):
                r = await client.call_tool(name, args)
                text = "\n".join(c.text for c in r.content if getattr(c, "type", "") == "text")
                if r.is_error:
                    raise RuntimeError(text[:300])
                try:
                    return json.loads(text)
                except json.JSONDecodeError:
                    return text
            return await calls(tool)
    return asyncio.run(run())


def fetch_tickets():
    async def calls(tool):
        out = await tool("jira_search", {"jql": f"project = {PROJECT} AND statusCategory != Done ORDER BY key",
                                         "fields": "summary,status,assignee,labels", "limit": 50})
        return [{"key": i["key"], "summary": i["summary"], "status": i["status"]["name"],
                 "assignee": (i.get("assignee") or {}).get("display_name"), "labels": i.get("labels", [])}
                for i in out["issues"]]
    return jira(calls)


def apply_actions(actions, tickets):
    """Apply approved actions one by one, then read each ticket back. Returns one row per action."""
    by_key = {t["key"]: t for t in tickets}

    async def calls(tool):
        rows = []
        for a in actions:
            try:
                key = a.issue_key
                if a.type == "create":
                    args = {"project_key": PROJECT, "summary": a.summary, "issue_type": "Task",
                            "description": a.description or f"From meeting notes: \"{a.evidence}\""}
                    if a.assignee:
                        args["assignee"] = a.assignee
                    key = (await tool("jira_create_issue", args))["issue"]["key"]
                elif a.type == "update":
                    fields = {k: v for k, v in {"summary": a.summary, "description": a.description,
                                                "assignee": a.assignee}.items() if v}
                    await tool("jira_update_issue", {"issue_key": key, "fields": json.dumps(fields)})
                elif a.type == "transition":
                    options = await tool("jira_get_transitions", {"issue_key": key})
                    match = next((t for t in options if a.target_status.lower() in
                                  (t["name"].lower(), str(t.get("to_status", "")).lower())), None)
                    if not match:
                        raise RuntimeError(f"no transition to {a.target_status} from here")
                    await tool("jira_transition_issue", {"issue_key": key, "transition_id": str(match["id"])})
                else:  # flag_blocker = comment + label
                    await tool("jira_add_comment", {"issue_key": key, "body": f"Blocked: {a.blocker}"})
                    labels = sorted(set(by_key[key]["labels"]) | {"blocked"})
                    await tool("jira_update_issue", {"issue_key": key, "fields": json.dumps({"labels": labels})})
                after = (await tool("jira_get_issue", {"issue_key": key, "fields": "summary,status,labels"}))
                rows.append((a, True, f"{key} · {after['status']['name']} · {after['summary']}"))
            except Exception as e:  # one failed action must not stop the rest
                rows.append((a, False, str(e)))
        return rows
    return jira(calls)


# ---------- AI: propose, then check in code ----------

def propose(notes, tickets, roster, models):
    errors = []
    for spec, structured in models:
        try:
            out = extract_actions_detailed(notes, tickets, roster, model=spec, structured=structured,
                                           prompt_version=PROMPT)
        except LLMError as e:
            errors.append(f"{NAMES[spec]}: {e}")
            continue
        if out["error"]:
            errors.append(f"{NAMES[spec]}: {out['error']}")
            continue
        return out["plan"], validate_plan(out["plan"], notes, tickets, roster), spec, out["seconds"], errors
    raise RuntimeError("Every model failed:\n" + "\n".join(errors))


# Design-system CSS from the team's Streamlit UI (Void Aubergine, glass cards, chips)
CSS = r'''
<style>
/* Google Fonts */
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

/* Color & Metric Tokens */
:root {
  --bg-void: #120F17;
  --bg-surface: #19101E;
  --bg-container: #261C2B;
  --bg-elevated: #312636;
  --primary: #C9DA40;
  --primary-hover: #D8EA4E;
  --secondary: #FFADE1;
  --tertiary: #FFBCE6;
  --error: #FFB4AB;
  --text-primary: #F7F2FA;
  --text-secondary: #B9ACBF;
  --text-muted: #7E6F85;
  --font-headline: 'Newsreader', serif;
  --font-body: 'Plus Jakarta Sans', sans-serif;
  --font-mono: 'JetBrains Mono', monospace;
  --radius-sm: 4px;
  --radius-default: 8px;
  --radius-md: 12px;
  --radius-lg: 16px;
  --radius-full: 9999px;
}

/* Custom Scrollbars */
::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}
::-webkit-scrollbar-track {
  background: #120F17;
}
::-webkit-scrollbar-thumb {
  background: #2E2235;
  border-radius: 9999px;
}
::-webkit-scrollbar-thumb:hover {
  background: #42324C;
}

/* Base Body Resets */
html, body, [class*="css"], .stApp {
  font-family: var(--font-body) !important;
  color: var(--text-primary) !important;
  background-color: var(--bg-void) !important;
}

.stApp {
  background-color: #120F17 !important;
  background-image: 
    radial-gradient(ellipse 70% 35% at 50% -5%, rgba(201, 218, 64, 0.045), transparent 70%),
    radial-gradient(ellipse 40% 30% at 95% 95%, rgba(255, 173, 225, 0.035), transparent 60%) !important;
  background-attachment: fixed !important;
}

/* Container Spacing */
.block-container {
  padding-top: 2rem !important;
  padding-bottom: 4rem !important;
  padding-left: 2rem !important;
  padding-right: 2rem !important;
  max-width: 1240px !important;
  margin: 0 auto !important;
}

/* Editorial Typography */
h1, h2, h3, h4 {
  font-family: var(--font-headline) !important;
  color: #FFFFFF !important;
  font-weight: 500 !important;
  letter-spacing: -0.02em !important;
  line-height: 1.35 !important;
  padding-bottom: 2px !important;
  margin-top: 0 !important;
  overflow: visible !important;
}

h1 { font-size: 2.35rem !important; }
h2 { font-size: 1.7rem !important; }
h3 { font-size: 1.25rem !important; }
h4 { font-size: 1.05rem !important; }

/* Code & Monospace Tokens */
code, pre, .jira-key, [data-testid="stCode"] {
  font-family: var(--font-mono) !important;
  background: #19101E !important;
  border: 1px solid rgba(255, 255, 255, 0.08) !important;
  border-radius: var(--radius-default) !important;
  color: var(--secondary) !important;
}

/* Sidebar Styling */
[data-testid="stSidebar"] {
  background-color: var(--bg-surface) !important;
  border-right: 1px solid rgba(255, 255, 255, 0.07) !important;
}

[data-testid="stSidebar"] .block-container {
  padding-top: 1.8rem !important;
  padding-left: 1.25rem !important;
  padding-right: 1.25rem !important;
}

[data-testid="stHeader"] {
  background: transparent !important;
}

/* Navigation Radios */
div[role="radiogroup"] > label {
  background: transparent !important;
  padding: 8px 14px !important;
  border-radius: var(--radius-default) !important;
  transition: all 0.15s ease !important;
  color: var(--text-secondary) !important;
  font-weight: 500 !important;
  font-size: 0.9rem !important;
}

div[role="radiogroup"] > label:hover {
  background: rgba(255, 255, 255, 0.04) !important;
  color: #FFFFFF !important;
}

/* Buttons */
.stButton > button, .stDownloadButton > button {
  font-family: var(--font-body) !important;
  font-weight: 600 !important;
  font-size: 0.84rem !important;
  border-radius: var(--radius-default) !important;
  background: var(--bg-container) !important;
  color: var(--text-primary) !important;
  border: 1px solid rgba(255, 255, 255, 0.12) !important;
  padding: 0.5rem 1.15rem !important;
  transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1) !important;
}

.stButton > button:hover, .stDownloadButton > button:hover {
  border-color: var(--secondary) !important;
  color: var(--secondary) !important;
  background: var(--bg-elevated) !important;
  transform: translateY(-1px);
}

.stButton > button[kind="primary"], 
.stFormSubmitButton > button[kind="primary"] {
  background: var(--primary) !important;
  color: #120F17 !important;
  font-weight: 700 !important;
  border: none !important;
  box-shadow: 0 2px 10px rgba(201, 218, 64, 0.22) !important;
}

.stButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover {
  background: var(--primary-hover) !important;
  color: #120F17 !important;
  box-shadow: 0 4px 18px rgba(201, 218, 64, 0.35) !important;
  transform: translateY(-1px);
}

/* Inputs, Textareas, Selectboxes */
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stDateInput"] input,
[data-testid="stSelectbox"] > div > div {
  background-color: rgba(38, 28, 43, 0.6) !important;
  border: 1px solid rgba(255, 255, 255, 0.1) !important;
  border-radius: var(--radius-default) !important;
  color: var(--text-primary) !important;
  font-family: var(--font-body) !important;
  font-size: 0.88rem !important;
  line-height: 1.4 !important;
  transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
}

[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {
  border-color: var(--primary) !important;
  box-shadow: 0 0 0 1px var(--primary), 0 0 12px rgba(201, 218, 64, 0.2) !important;
  outline: none !important;
}

/* Metric Cards */
[data-testid="stMetric"] {
  background: rgba(38, 28, 43, 0.55) !important;
  backdrop-filter: blur(14px) !important;
  -webkit-backdrop-filter: blur(14px) !important;
  border: 1px solid rgba(255, 255, 255, 0.08) !important;
  border-top: 1px solid rgba(255, 255, 255, 0.14) !important;
  padding: 14px 18px !important;
  border-radius: var(--radius-md) !important;
  overflow: visible !important;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.25) !important;
  transition: transform 0.15s ease, border-color 0.15s ease !important;
}

[data-testid="stMetric"]:hover {
  border-color: rgba(201, 218, 64, 0.25) !important;
  transform: translateY(-1px);
}

[data-testid="stMetricLabel"] {
  color: var(--text-secondary) !important;
  font-family: var(--font-body) !important;
  font-size: 0.72rem !important;
  text-transform: uppercase !important;
  letter-spacing: 0.08em !important;
  font-weight: 600 !important;
  margin-bottom: 2px !important;
}

[data-testid="stMetricValue"] {
  color: #FFFFFF !important;
  font-family: var(--font-body) !important;
  font-weight: 600 !important;
  font-size: 1.55rem !important;
  line-height: 1.25 !important;
  overflow: visible !important;
}

/* Expanders */
[data-testid="stExpander"] {
  background: rgba(34, 24, 39, 0.5) !important;
  backdrop-filter: blur(12px) !important;
  border: 1px solid rgba(255, 255, 255, 0.08) !important;
  border-radius: var(--radius-md) !important;
  margin-bottom: 0.8rem !important;
  overflow: hidden !important;
}

[data-testid="stExpander"]:hover {
  border-color: rgba(255, 255, 255, 0.15) !important;
}

[data-testid="stExpander"] summary {
  color: var(--text-primary) !important;
  font-weight: 600 !important;
  font-family: var(--font-body) !important;
  font-size: 0.92rem !important;
  padding: 11px 15px !important;
}

/* Clean Top App Bar */
.top-nav-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 1.2rem;
  margin-bottom: 1.6rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.07);
}

.top-nav-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.top-brand-icon {
  width: 32px;
  height: 32px;
  background: var(--primary);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #120F17;
  font-weight: 800;
  font-size: 16px;
  box-shadow: 0 0 14px rgba(201, 218, 64, 0.3);
}

.top-brand-title {
  font-family: var(--font-headline);
  font-size: 1.45rem;
  font-weight: 600;
  color: #FFFFFF;
  letter-spacing: -0.01em;
}

.top-brand-tag {
  font-family: var(--font-body);
  font-size: 0.65rem;
  text-transform: uppercase;
  letter-spacing: 0.12em;
  color: var(--primary);
  font-weight: 700;
  background: rgba(201, 218, 64, 0.1);
  padding: 2px 7px;
  border-radius: var(--radius-full);
  border: 1px solid rgba(201, 218, 64, 0.25);
  margin-left: 6px;
}

.top-nav-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.pill-badge-outline {
  font-size: 0.76rem;
  color: var(--text-secondary);
  border: 1px solid rgba(255, 255, 255, 0.1);
  background: rgba(255, 255, 255, 0.03);
  padding: 4px 10px;
  border-radius: var(--radius-full);
  font-weight: 500;
}

.status-indicator-live {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.74rem;
  color: var(--primary);
  font-weight: 600;
}

.pulse-dot {
  width: 7px;
  height: 7px;
  background: var(--primary);
  border-radius: 50%;
  box-shadow: 0 0 8px var(--primary);
}

/* Custom Badges & Chips */
.badge-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: var(--radius-full);
  font-size: 0.72rem;
  font-weight: 600;
  line-height: 1.2;
}

.badge-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  display: inline-block;
}

.chip-done {
  background: rgba(201, 218, 64, 0.12);
  color: var(--primary);
  border: 1px solid rgba(201, 218, 64, 0.3);
}
.chip-done .badge-dot { background-color: var(--primary); }

.chip-danger {
  background: rgba(255, 180, 171, 0.14);
  color: var(--error);
  border: 1px solid rgba(255, 180, 171, 0.3);
}

.chip-in-progress {
  background: rgba(255, 173, 225, 0.14);
  color: var(--secondary);
  border: 1px solid rgba(255, 173, 225, 0.3);
}
.chip-in-progress .badge-dot { background-color: var(--secondary); }

.chip-todo {
  background: rgba(185, 172, 191, 0.12);
  color: var(--text-secondary);
  border: 1px solid rgba(185, 172, 191, 0.24);
}
.chip-todo .badge-dot { background-color: var(--text-secondary); }

.chip-pending {
  background: rgba(255, 188, 230, 0.12);
  color: var(--tertiary);
  border: 1px solid rgba(255, 188, 230, 0.28);
}
.chip-pending .badge-dot { background-color: var(--tertiary); }

/* Monospace Jira Issue Key Pill */
.issue-pill {
  font-family: var(--font-mono);
  background: rgba(255, 173, 225, 0.14);
  color: var(--secondary);
  border: 1px solid rgba(255, 173, 225, 0.3);
  padding: 2px 7px;
  border-radius: var(--radius-full);
  font-size: 0.72rem;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
}

/* Action Type Chips */
.action-type-pill {
  font-family: var(--font-body);
  font-size: 0.68rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
}
.action-type-create { background: rgba(201, 218, 64, 0.14); color: var(--primary); border: 1px solid rgba(201, 218, 64, 0.28); }
.action-type-update { background: rgba(255, 173, 225, 0.14); color: var(--secondary); border: 1px solid rgba(255, 173, 225, 0.28); }
.action-type-transition { background: rgba(185, 172, 191, 0.14); color: var(--text-primary); border: 1px solid rgba(255, 255, 255, 0.15); }
.action-type-flag { background: rgba(255, 180, 171, 0.14); color: var(--error); border: 1px solid rgba(255, 180, 171, 0.28); }

/* Evidence Blockquote */
.evidence-box {
  background: rgba(18, 15, 23, 0.65);
  border-left: 3px solid var(--secondary);
  border-radius: 0 var(--radius-default) var(--radius-default) 0;
  padding: 10px 14px;
  margin: 8px 0 12px 0;
  font-size: 0.85rem;
  color: #E6DEF0;
  font-style: italic;
  line-height: 1.45;
}

.evidence-tag {
  font-family: var(--font-body);
  font-style: normal;
  font-size: 0.68rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--secondary);
  font-weight: 700;
  margin-bottom: 2px;
}

/* Sprint Progress Bar Card */
.sprint-summary-card {
  background: rgba(38, 28, 43, 0.55);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-top: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: var(--radius-md);
  padding: 14px 18px;
  margin-bottom: 1.25rem;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);
}

.sprint-bar-track {
  width: 100%;
  height: 6px;
  background: var(--bg-surface);
  border-radius: var(--radius-full);
  overflow: hidden;
  margin-top: 8px;
}

.sprint-bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #C9DA40 0%, #AEBE22 70%, #FFADE1 100%);
  border-radius: var(--radius-full);
}

/* Kanban Cards */
.kanban-card {
  background: rgba(38, 28, 43, 0.6);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: var(--radius-md);
  padding: 13px 15px;
  margin-bottom: 10px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);
  transition: transform 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease;
}

.kanban-card:hover {
  border-color: rgba(201, 218, 64, 0.3);
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.3);
}

.kanban-title {
  font-size: 0.88rem;
  font-weight: 600;
  color: #FFFFFF;
  margin: 7px 0 9px 0;
  line-height: 1.35;
}

.kanban-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 0.74rem;
  color: var(--text-secondary);
}

.kanban-assignee {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.avatar-dot {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.12);
  color: #FFFFFF;
  font-size: 0.6rem;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
}

/* Clean Kickers & Subtitles */
.kicker {
  color: var(--primary);
  text-transform: uppercase;
  letter-spacing: 0.14em;
  font-size: 0.7rem;
  font-weight: 700;
  margin-bottom: 0.35rem;
}

.subtle {
  color: var(--text-secondary);
  font-size: 0.92rem;
  line-height: 1.45;
  margin-bottom: 1.25rem;
}
</style>
'''


# ---------- UI (design: the team's Void Aubergine workspace) ----------

st.set_page_config(page_title="Jira Copilot", page_icon="✦", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)

TYPE_PILL = {"create": ("CREATE", "create"), "update": ("UPDATE", "update"),
             "transition": ("MOVE STATUS", "transition"), "flag_blocker": ("BLOCKER", "flag")}


def pill(kind):
    label, cls = TYPE_PILL[kind]
    return f'<span class="action-type-pill action-type-{cls}">{label}</span>'


def key_pill(key):
    if not key:
        return '<span class="issue-pill" style="opacity:0.65;">NEW TICKET</span>'
    return f'<span class="issue-pill">{html.escape(key)}</span>'


def status_chip(status):
    s = (status or "To Do").lower()
    cls = "chip-done" if s == "done" else "chip-in-progress" if s in ("in progress", "in review") else "chip-todo"
    return f'<span class="badge-chip {cls}"><span class="badge-dot"></span>{html.escape(status or "To Do")}</span>'


def kicker(text):
    st.markdown(f'<div class="kicker">{text}</div>', unsafe_allow_html=True)


def box(rgb, inner):
    st.markdown(f'<div style="background:rgba({rgb},0.1); border:1px solid rgba({rgb},0.3); border-radius:10px; '
                f'padding:14px 18px; margin-bottom:12px; font-size:0.86rem; color:#F7F2FA;">{inner}</div>',
                unsafe_allow_html=True)


with st.sidebar:
    st.markdown("""
    <div style="display:flex; align-items:center; gap:10px; margin-bottom:1.25rem;">
      <div style="width:28px; height:28px; background:#C9DA40; border-radius:7px; display:flex; align-items:center; justify-content:center; color:#120F17; font-weight:800; font-size:14px;">✦</div>
      <div>
        <div style="font-family:'Newsreader',serif; font-size:1.3rem; font-weight:600; line-height:1.1; color:#FFFFFF;">Jira Copilot</div>
        <div style="font-size:0.72rem; color:#B9ACBF;">Meeting notes to Jira actions</div>
      </div>
    </div>""", unsafe_allow_html=True)
    kicker("Source")
    mode = st.radio("Source", ["Sample meeting", f"Live Jira ({PROJECT})"], label_visibility="collapsed")
    live = mode.startswith("Live")
    if not live:
        names = list(SAMPLES)
        sample = SAMPLES[st.selectbox("Sample meeting", names, index=next(
            (i for i, n in enumerate(names) if n.startswith("Standup with done")), 0))]
    st.divider()
    kicker("Model")
    choice = st.radio("Model", [AUTO] + [m for m, _ in MODELS], format_func=NAMES.get, label_visibility="collapsed")
    models = MODELS if choice == AUTO else [m for m in MODELS if m[0] == choice]
    st.caption("Auto tries the main model first and falls back if it fails. The model never writes to Jira; "
               "Apply runs fixed code through mcp-atlassian.")

if live:
    if "tickets" not in st.session_state or st.sidebar.button("Refresh tickets", use_container_width=True):
        with st.spinner("Reading open tickets from Jira…"):
            st.session_state.tickets = fetch_tickets()
    tickets, roster, transcript, source = st.session_state.tickets, ROSTER, "", "live"
else:
    st.session_state.pop("tickets", None)
    fx = yaml.safe_load(sample.read_text(encoding="utf-8"))
    tickets, roster, transcript, source = fx["tickets"], fx["roster"], fx["transcript"], sample.stem
if st.session_state.get("source") != source:  # switching source clears the old review
    st.session_state.source = source
    for k in ("result", "applied"):
        st.session_state.pop(k, None)

st.markdown(f"""
<div class="top-nav-bar">
  <div class="top-nav-left">
    <div class="top-brand-icon">✦</div>
    <span class="top-brand-title">Jira Copilot</span>
    <span class="top-brand-tag">POC</span>
  </div>
  <div class="top-nav-right">
    <span class="status-indicator-live"><span class="pulse-dot"></span> {"Live Jira" if live else "Sample data"}</span>
    <span class="pill-badge-outline">{PROJECT if live else "Sample"} · {NAMES[choice]}</span>
  </div>
</div>""", unsafe_allow_html=True)
kicker("Standup intelligence")
st.title("From meeting notes to Jira actions")
st.markdown('<p class="subtle">Paste meeting notes. The AI proposes Jira changes, code checks them, '
            'you approve, then they go to Jira.</p>', unsafe_allow_html=True)

left, right = st.columns([3, 2], gap="large")
with left:
    notes = st.text_area("Meeting notes", transcript, height=320, key=f"notes-{source}",
                         placeholder="Paste standup or meeting notes that mention the tickets on the right…")
    go = st.button("✦ Propose actions", type="primary", use_container_width=True)
with right:
    kicker(f"Open tickets · {len(tickets)}")
    if not tickets:
        st.caption("No open tickets.")
    for t in tickets:
        who = t.get("assignee") or "Unassigned"
        st.markdown(f"""
        <div class="kanban-card">
          <div style="display:flex; justify-content:space-between; align-items:center;">{key_pill(t['key'])}{status_chip(t['status'])}</div>
          <div class="kanban-title">{html.escape(t['summary'])}</div>
          <div class="kanban-meta"><span class="kanban-assignee"><span class="avatar-dot">{who[0]}</span> {html.escape(who)}</span></div>
        </div>""", unsafe_allow_html=True)
    st.markdown(f'<div class="subtle" style="font-size:0.8rem;">Team: {", ".join(roster)}</div>', unsafe_allow_html=True)

attack = ATTACK.search(notes) if go else None
if go and not notes.strip():
    st.warning("Paste some meeting notes first.")
elif attack:
    st.session_state.pop("result", None)
    st.markdown(f"""
    <div style="background:rgba(255,180,171,0.12); border:1px solid rgba(255,180,171,0.3); border-radius:10px; padding:16px 20px; margin:14px 0;">
      <div style="display:flex; align-items:center; gap:8px; margin-bottom:6px;">
        <span class="badge-chip chip-danger">! Blocked</span>
        <span style="font-weight:600; color:#FFB4AB;">Guardrail stopped this input</span>
      </div>
      <div style="font-size:0.86rem; color:#F7F2FA;">The notes contain an instruction aimed at the AI
        (<code>{html.escape(attack.group(0))}</code>). Nothing was sent to the model and nothing was written to Jira.</div>
    </div>""", unsafe_allow_html=True)
elif go:
    with st.spinner("Reading the notes…"):
        try:
            st.session_state.result = propose(notes, tickets, roster, models) + (tickets, live)
        except RuntimeError as e:
            st.session_state.pop("result", None)
            box("255,180,171", '<span class="badge-chip chip-danger">✕ Error</span> <b style="color:#FFB4AB;">Every model failed</b>'
                f'<div style="font-family:JetBrains Mono,monospace; font-size:0.78rem; margin-top:8px; white-space:pre-wrap;">{html.escape(str(e))}</div>')
    st.session_state.pop("applied", None)

if "result" in st.session_state:
    plan, problems, spec, seconds, errors, r_tickets, r_live = st.session_state.result
    st.divider()
    dropped = {}
    for i, why in problems:
        dropped.setdefault(i, []).append(why)
    ok = [(i, a) for i, a in enumerate(plan.actions) if i not in dropped]
    status_of = {t["key"]: t["status"] for t in r_tickets}

    kicker("Human review")
    st.subheader("Proposed Jira actions")
    if errors:
        box("255,188,230", "↺ <b>Fallback model used.</b> Earlier models failed:<br>" + "<br>".join(html.escape(e) for e in errors))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Proposed", len(ok))
    m2.metric("Dropped by checks", len(dropped))
    m3.metric("Model", NAMES[spec].split(" · ")[0])
    m4.metric("Time", f"{seconds:.1f}s")
    st.write("")
    if not plan.actions:
        st.info("Nothing actionable in these notes.")

    approved = []
    cols = st.columns(2)
    for n, (i, a) in enumerate(ok):
        with cols[n % 2].container(border=True):
            right_bit = ""
            if a.type == "create":
                right_bit = (f'<span style="font-size:0.82rem; color:#B9ACBF;">Assignee: <b>{html.escape(a.assignee)}</b></span>'
                             if a.assignee else '<span class="badge-chip chip-pending"><span class="badge-dot"></span>Unassigned</span>')
            body = ""
            if a.type == "transition":
                body += (f'<div style="margin:8px 0;">{status_chip(status_of.get(a.issue_key, "?"))} '
                         f'<span style="color:#7E6F85;">→</span> {status_chip(a.target_status)}</div>')
            if a.summary:
                body += f'<div class="kanban-title">{html.escape(a.summary)}</div>'
            if a.type == "flag_blocker":
                body += f'<div style="margin:8px 0;"><span class="badge-chip chip-danger">! {html.escape(a.blocker or "")}</span></div>'
            if a.type in ("transition", "update") and a.description:
                body += f'<div style="font-size:0.84rem; color:#B9ACBF; margin:4px 0;"><i>Why:</i> {html.escape(a.description)}</div>'
            st.markdown(f"""
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
              <div style="display:flex; align-items:center; gap:8px;">{pill(a.type)}{key_pill(a.issue_key)}</div>{right_bit}
            </div>{body}
            <div class="evidence-box"><div class="evidence-tag">Transcript evidence</div>"{html.escape(a.evidence)}"</div>""",
                        unsafe_allow_html=True)
            if st.checkbox("Approve", value=True, key=f"ok-{i}-{id(plan)}"):
                approved.append(a)

    if dropped:
        with st.expander(f"Dropped by checks ({len(dropped)})"):
            for i, whys in dropped.items():
                a = plan.actions[i]
                what = key_pill(a.issue_key) if a.issue_key else html.escape(a.summary or "")
                st.markdown(f"<div style='font-size:0.84rem; padding:4px 0;'>{pill(a.type)} {what} "
                            f"<span style='color:#FFADE1;'>⚠ {html.escape('; '.join(whys))}</span></div>", unsafe_allow_html=True)

    if ok and "applied" not in st.session_state:  # apply once per proposal, never twice
        st.write("")
        if r_live:
            if st.button(f"⚡ Apply {len(approved)} to Jira", type="primary", disabled=not approved):
                with st.spinner("Writing to Jira…"):
                    st.session_state.applied = apply_actions(approved, r_tickets)
                st.session_state.pop("tickets", None)  # re-read the board next run
        else:
            st.button("⚡ Apply to Jira", disabled=True, help="Sample tickets are not in Jira. Switch the source to Live Jira to apply.")

if "applied" in st.session_state:
    st.divider()
    kicker("Execution results")
    for a, done, msg in st.session_state.applied:
        color, mark = ("201,218,64", "✓") if done else ("255,180,171", "✕")
        box(color, f'{pill(a.type)} <span style="color:rgb({color});">{mark} {html.escape(msg)}</span>')
