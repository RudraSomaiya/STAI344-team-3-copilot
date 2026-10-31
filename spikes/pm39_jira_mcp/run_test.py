"""PM-39 spike: can a local instruct model drive Jira through the Jira MCP server?

Runs four scenarios (create, update, transition to Done, JQL search) against a
TEST Jira project, checks each result directly through MCP, and writes results.md.

--model takes any core/llm.py spec (laptop or cloud, e.g. groq:openai/gpt-oss-120b);
cloud keys come from the repo-root .env. Usage (from the repo root):
    .venv\\Scripts\\python spikes\\pm39_jira_mcp\\run_test.py --runs 3
"""

import argparse
import asyncio
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from mcp import Client, StdioServerParameters

HERE = Path(__file__).parent
sys.path.append(str(HERE.parent.parent))
from core.llm import chat, tool_message  # noqa: E402

# Only these tools are exposed to the model. Nothing that deletes.
TOOLS = [
    "jira_search",
    "jira_get_issue",
    "jira_create_issue",
    "jira_update_issue",
    "jira_get_transitions",
    "jira_transition_issue",
]
MAX_TURNS = 8
MAX_TOOL_RESULT_CHARS = 4000

SYSTEM_PROMPT = """You are a Jira assistant for a software team.
Use the tools to do exactly what the user asks, then reply with one short sentence
that names the issue keys you touched.
Rules:
- Only work in Jira project {project}. Use issue type "Task" when creating.
- To move an issue to a new status, first call jira_get_transitions, then
  jira_transition_issue with the matching transition id.
- Use JQL for searches, for example: project = {project} AND summary ~ "login".
"""

# v2 adds two rules after v1's run 1 showed the model inventing a key after a JQL error.
PROMPTS = {
    "v1": SYSTEM_PROMPT,
    "v2": SYSTEM_PROMPT + """- If a tool returns an error, read it, fix your arguments and call the tool again.
- Never state an issue key that did not appear in a tool result. If you cannot find it, say so.
""",
}


def load_config():
    load_dotenv(HERE / ".env")
    missing = [k for k in ("JIRA_URL", "JIRA_USERNAME", "JIRA_API_TOKEN", "JIRA_TEST_PROJECT") if not os.getenv(k)]
    if missing:
        sys.exit(f"Missing in {HERE / '.env'}: {', '.join(missing)}. Copy .env.example and fill it in.")
    return {
        "project": os.environ["JIRA_TEST_PROJECT"].upper(),
        "model": os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
    }


def server_params(project):
    env = {
        "JIRA_URL": os.environ["JIRA_URL"],
        "JIRA_USERNAME": os.environ["JIRA_USERNAME"],
        "JIRA_API_TOKEN": os.environ["JIRA_API_TOKEN"],
        "JIRA_PROJECTS_FILTER": project,
        "ENABLED_TOOLS": ",".join(TOOLS),
    }
    return StdioServerParameters(command="uvx", args=["mcp-atlassian"], env=env)


def guard(name, args, project):
    """Refuse any call that would touch a project other than the test project."""
    if name == "jira_create_issue" and str(args.get("project_key", "")).upper() != project:
        return f"Refused: issues may only be created in project {project}."
    key = args.get("issue_key")
    if key and not str(key).upper().startswith(f"{project}-"):
        return f"Refused: {key} is outside test project {project}."
    return None


def result_text(result):
    text = "\n".join(c.text for c in result.content if getattr(c, "type", "") == "text")
    return text[:MAX_TOOL_RESULT_CHARS]


def find_value(obj, key):
    """First value for `key` anywhere in nested JSON."""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            found = find_value(v, key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = find_value(v, key)
            if found is not None:
                return found
    return None


def parse_json(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {}


async def get_issue(client, key):
    result = await client.call_tool("jira_get_issue", {"issue_key": key})
    return parse_json(result_text(result))


def clean_schema(node):
    """Drop JSON-schema keys some cloud providers reject in tool definitions."""
    if isinstance(node, dict):
        return {k: clean_schema(v) for k, v in node.items() if k not in ("$schema",)}
    if isinstance(node, list):
        return [clean_schema(v) for v in node]
    return node


async def run_agent(client, model, tools, project, instruction, prompt="v1"):
    """Let the model call tools until it answers. Returns (answer, calls, seconds)."""
    messages = [
        {"role": "system", "content": PROMPTS[prompt].format(project=project)},
        {"role": "user", "content": instruction},
    ]
    calls = []
    seconds = 0.0  # model and tool time only; rate-limit pacing for cloud models is excluded
    for _ in range(MAX_TURNS):
        reply = chat(model, messages, tools=tools)
        seconds += reply.seconds
        messages.append(reply.assistant_message)
        if not reply.tool_calls:
            return reply.content, calls, seconds
        for tc in reply.tool_calls:
            refused = guard(tc.name, tc.arguments, project)
            if refused:
                output, ok = refused, False
            elif tc.name not in TOOLS:
                output, ok = f"Unknown tool {tc.name}.", False
            else:
                start = time.perf_counter()
                result = await client.call_tool(tc.name, tc.arguments)
                seconds += time.perf_counter() - start
                output, ok = result_text(result), not result.is_error
            calls.append({"tool": tc.name, "args": tc.arguments, "ok": ok, "output": output})
            messages.append(tool_message(model, tc, output))
    return "(gave up: turn limit reached)", calls, seconds


def made_up_keys(answer, calls, project):
    """Issue keys the model stated that no tool result ever contained."""
    seen = " ".join(c["output"] for c in calls)
    return sorted(k for k in set(re.findall(rf"\b{project}-\d+\b", answer)) if k not in seen)


async def run_once(client, model, tools, project, run_no, prompt):
    tag = f"PM-39 MCP test run {run_no} {datetime.now():%H%M%S}"
    rows = []

    async def agent(instruction):
        return await run_agent(client, model, tools, project, instruction, prompt)

    # 1. Create
    answer, calls, secs = await agent(
        f'Create a task titled "{tag}: build login page" with the description '
        f'"Login form with email and password."',
    )
    key = next(
        (find_value(parse_json(c["output"]), "key") for c in calls if c["tool"] == "jira_create_issue" and c["ok"]),
        None,
    )
    issue = await get_issue(client, key) if key else {}
    passed = bool(key) and "build login page" in str(find_value(issue, "summary"))
    rows.append(("create", passed, key or "-", calls, secs, answer))
    if not key:
        return rows

    # 2. Update
    answer, calls, secs = await agent(
        f'Rename issue {key} to "{tag}: build login and signup page".',
    )
    issue = await get_issue(client, key)
    passed = "signup" in str(find_value(issue, "summary"))
    rows.append(("update", passed, key, calls, secs, answer))

    # 3. Transition to Done
    answer, calls, secs = await agent(f"Move {key} to Done.")
    issue = await get_issue(client, key)
    status = find_value(issue, "status")
    status_name = status.get("name", "") if isinstance(status, dict) else str(status)
    passed = status_name.lower() in ("done", "closed")
    rows.append(("transition", passed, f"{key} -> {status_name}", calls, secs, answer))

    # 4. JQL search, without giving the key
    answer, calls, secs = await agent(
        f'Which issue is about the "login and signup page" from {tag.split(":")[0]}? Give me its key.',
    )
    used_search = any(c["tool"] == "jira_search" and c["ok"] for c in calls)
    passed = used_search and key in answer
    rows.append(("search", passed, key, calls, secs, answer))
    return rows


def write_report(model, project, prompt, all_rows, out_name):
    lines = [
        "# PM-39 results: Jira MCP tool calling",
        "",
        f"Run at {datetime.now():%Y-%m-%d %H:%M}. Model `{model}`, server `mcp-atlassian`, test project `{project}`, system prompt `{prompt}`.",
        "",
        "| Run | Scenario | Pass | Issue | Tool calls | Made-up keys | Seconds |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for run_no, rows in enumerate(all_rows, 1):
        for scenario, passed, issue, calls, secs, answer in rows:
            names = ", ".join(c["tool"] + ("" if c["ok"] else " (failed)") for c in calls) or "none"
            invented = ", ".join(made_up_keys(answer, calls, project)) or "-"
            lines.append(f"| {run_no} | {scenario} | {'yes' if passed else 'NO'} | {issue} | {names} | {invented} | {secs:.1f} |")

    flat = [r for rows in all_rows for r in rows]
    total = sum(1 for r in flat if r[1])
    lines += ["", f"Passed {total} of {len(flat)} scenario runs.", "", "## Model answers and failed calls", ""]
    for run_no, rows in enumerate(all_rows, 1):
        for scenario, passed, _, calls, _, answer in rows:
            lines.append(f"- Run {run_no} {scenario}: {answer.strip()[:200] or '(empty)'}")
            for c in calls:
                if not c["ok"] or c["tool"] == "jira_search":
                    lines.append(f"    - `{c['tool']}` {json.dumps(c['args'])[:200]} -> {c['output'][:200]}")
    (HERE / out_name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--prompt", choices=sorted(PROMPTS), default="v1")
    parser.add_argument("--model", help="core/llm.py spec; default OLLAMA_MODEL from .env or qwen2.5:7b")
    args = parser.parse_args()
    cfg = load_config()
    if args.model:
        cfg["model"] = args.model
    # Keep the original PM-39 result files; other models get their own file.
    slug = re.sub(r"[^a-z0-9]+", "-", cfg["model"].lower()).strip("-")
    out_name = f"results_{args.prompt}.md" if not args.model else f"results_{args.prompt}_{slug}.md"

    async with Client(server_params(cfg["project"])) as client:
        listed = (await client.list_tools()).tools
        tools = [
            {"type": "function", "function": {"name": t.name, "description": t.description or "", "parameters": clean_schema(t.input_schema)}}
            for t in listed if t.name in TOOLS
        ]
        missing = set(TOOLS) - {t["function"]["name"] for t in tools}
        if missing:
            print(f"Warning: server does not offer {sorted(missing)}")

        all_rows = []
        for run_no in range(1, args.runs + 1):
            print(f"--- run {run_no} ---")
            all_rows.append(await run_once(client, cfg["model"], tools, cfg["project"], run_no, args.prompt))
    write_report(cfg["model"], cfg["project"], args.prompt, all_rows, out_name)


if __name__ == "__main__":
    asyncio.run(main())
