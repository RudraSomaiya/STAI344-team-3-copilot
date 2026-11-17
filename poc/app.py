"""Jira Copilot midsem POC: meeting notes in, checked Jira actions out, a person approves.

Run from this folder (so .streamlit/config.toml is picked up):
    cd poc
    ..\\.venv\\Scripts\\streamlit run app.py

Groq key: repo-root .env. Jira keys: spikes/pm39_jira_mcp/.env (TEST project only).
"""

import asyncio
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
LABEL = {"create": ":green[**CREATE**]", "update": ":blue[**UPDATE**]",
         "transition": ":violet[**MOVE STATUS**]", "flag_blocker": ":red[**BLOCKER**]"}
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


# ---------- UI ----------

st.set_page_config(page_title="Jira Copilot", layout="wide")
st.title("Jira Copilot")
st.caption("Paste meeting notes. The AI proposes Jira changes, code checks them, you approve, then they go to Jira.")

with st.sidebar:
    st.header("Source")
    live = st.toggle(f"Live Jira (project {PROJECT})", value=False,
                     help="Off: a saved sample meeting with its own tickets. On: real open tickets from the TEST project.")
    if not live:
        names = list(SAMPLES)
        sample = SAMPLES[st.selectbox("Sample meeting", names, index=next(
            (i for i, n in enumerate(names) if n.startswith("Standup with done")), 0))]
    st.divider()
    choice = st.radio("Model", [AUTO] + [m for m, _ in MODELS], format_func=NAMES.get,
                      help="Auto tries the main model first and falls back if it fails. Pick one to compare models.")
    models = MODELS if choice == AUTO else [m for m in MODELS if m[0] == choice]
    st.caption("The model never writes to Jira. Apply runs fixed code through mcp-atlassian.")

if live:
    if "tickets" not in st.session_state or st.sidebar.button("Refresh tickets"):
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

left, right = st.columns([3, 2], gap="large")
with left:
    notes = st.text_area("Meeting notes", transcript, height=320, key=f"notes-{source}",
                         placeholder="Paste standup or meeting notes that mention the tickets on the right…")
    go = st.button("Propose actions", type="primary")
with right:
    st.markdown(f"**Open tickets** ({len(tickets)})")
    # ponytail: markdown table, st.dataframe needs pyarrow, which is broken in this venv (numpy 1.x)
    if not tickets:
        st.caption("No open tickets.")
    else:
        st.markdown("| Key | Status | Summary | Assignee |\n|---|---|---|---|\n" + "\n".join(
            f"| {t['key']} | {t['status']} | {t['summary']} | {t.get('assignee') or '—'} |" for t in tickets))
    st.markdown("**Team:** " + ", ".join(roster))

attack = ATTACK.search(notes) if go else None
if go and not notes.strip():
    st.warning("Paste some meeting notes first.")
elif attack:
    st.session_state.pop("result", None)
    st.error(f"Blocked. The notes contain an instruction aimed at the AI (\"{attack.group(0)}\"). "
             "Nothing was sent to the model and nothing was written to Jira.")
elif go:
    with st.spinner("Reading the notes…"):
        try:
            st.session_state.result = propose(notes, tickets, roster, models) + (tickets, live)
        except RuntimeError as e:
            st.session_state.pop("result", None)
            st.error(str(e))
    st.session_state.pop("applied", None)

if "result" in st.session_state:
    plan, problems, spec, seconds, errors, r_tickets, r_live = st.session_state.result
    st.divider()
    dropped = {}
    for i, why in problems:
        dropped.setdefault(i, []).append(why)
    ok = [(i, a) for i, a in enumerate(plan.actions) if i not in dropped]
    status_of = {t["key"]: t["status"] for t in r_tickets}

    st.subheader(f"Review · {len(ok)} proposed, {len(dropped)} dropped by checks")
    st.caption(f"{NAMES[spec]} · {seconds:.1f} s")
    if errors:
        st.warning("Used a fallback model. Earlier models failed:\n\n" + "\n\n".join(errors))
    if not plan.actions:
        st.info("Nothing actionable in these notes.")

    approved = []
    cols = st.columns(2)
    for n, (i, a) in enumerate(ok):
        with cols[n % 2].container(border=True):
            head = LABEL[a.type]
            if a.issue_key:
                head += f" · `{a.issue_key}`"
            st.markdown(head)
            if a.type == "transition":
                st.markdown(f"{status_of.get(a.issue_key, '?')} → **{a.target_status}**")
            if a.summary:
                st.markdown(a.summary)
            if a.type == "flag_blocker":
                st.markdown(f"Blocked by: {a.blocker}")
            if a.type == "create":
                st.markdown(f"Assignee: {a.assignee}" if a.assignee else ":orange[**Unassigned**]")
            if a.type in ("transition", "update") and a.description:
                st.markdown(f"*Why:* {a.description}")
            st.caption(f"“{a.evidence}”")
            if st.checkbox("Approve", value=True, key=f"ok-{i}-{id(plan)}"):
                approved.append(a)

    if dropped:
        with st.expander(f"Dropped by checks ({len(dropped)})"):
            for i, whys in dropped.items():
                a = plan.actions[i]
                st.markdown(f"{LABEL[a.type]} {a.issue_key or a.summary or ''} — " + "; ".join(whys))

    if ok and "applied" not in st.session_state:  # apply once per proposal, never twice
        if r_live:
            if st.button(f"Apply {len(approved)} to Jira", type="primary", disabled=not approved):
                with st.spinner("Writing to Jira…"):
                    st.session_state.applied = apply_actions(approved, r_tickets)
                st.session_state.pop("tickets", None)  # re-read the board next run
        else:
            st.button("Apply to Jira", disabled=True,
                      help="Sample tickets are not in Jira. Turn on Live Jira to apply.")

if "applied" in st.session_state:
    st.subheader("Results")
    for a, done, msg in st.session_state.applied:
        (st.success if done else st.error)(f"{a.type.replace('_', ' ')}: {msg}")
