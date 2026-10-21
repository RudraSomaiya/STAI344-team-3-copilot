"""Score the transcript-to-actions prompt against the meeting fixtures (PM-42).

Needs Ollama running. From the repo root:
    python evals/run_actions_eval.py --prompt v1 --runs 3
"""

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))
from core.actions import extract_actions, validate_plan  # noqa: E402

FIXTURES = ROOT / "evals" / "data" / "meetings"
RESULTS = ROOT / "evals" / "results"


def words(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def matches(gold, action):
    if gold["type"] != action.type:
        return False
    if "issue_key" in gold and gold["issue_key"] != action.issue_key:
        return False
    if "target_status" in gold and gold["target_status"] != action.target_status:
        return False
    if gold.get("assignee"):
        if not action.assignee or action.assignee.split()[0].lower() != gold["assignee"].lower():
            return False
    text = words(f"{action.summary} {action.description}")
    return all(text & {w.lower() for w in group} for group in gold.get("keywords", []))


def score(expected, actions):
    """Match each expected action to at most one proposed action. Required items first."""
    used, found, missed = set(), [], []
    for gold in sorted(expected, key=lambda g: g.get("optional", False)):
        hit = next((i for i, a in enumerate(actions) if i not in used and matches(gold, a)), None)
        if hit is not None:
            used.add(hit)
            if not gold.get("optional"):
                found.append(gold)
        elif not gold.get("optional"):
            missed.append(gold)
    extras = [i for i in range(len(actions)) if i not in used]
    return found, missed, extras


def describe_gold(g):
    bits = [g["type"], g.get("issue_key"), g.get("target_status"), g.get("assignee")]
    if g.get("keywords"):
        bits.append("/".join(group[0] for group in g["keywords"]))
    return " ".join(b for b in bits if b)


def describe_action(a):
    bits = [a.type, a.issue_key, a.target_status and f"-> {a.target_status}", a.assignee and f"@{a.assignee}"]
    text = " ".join(b for b in bits if b)
    if a.summary:
        text += f': "{a.summary}"'
    if a.blocker:
        text += f" (blocker: {a.blocker})"
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", default="v1")
    parser.add_argument("--model", default="qwen2.5:7b")
    parser.add_argument("--runs", type=int, default=1)
    args = parser.parse_args()

    fixtures = [(p, yaml.safe_load(p.read_text(encoding="utf-8"))) for p in sorted(FIXTURES.glob("*.yaml"))]
    summary = ["| Run | Meeting | Expected found | Extra actions | Failed validation | Invented keys | Seconds |",
               "| --- | --- | --- | --- | --- | --- | --- |"]
    details = []
    totals = {"found": 0, "required": 0, "extras": 0, "actions": 0, "invalid": 0, "invented": 0}

    for run in range(1, args.runs + 1):
        for path, fx in fixtures:
            plan, secs = extract_actions(fx["transcript"], fx["tickets"], fx["roster"],
                                         model=args.model, prompt_version=args.prompt, today=fx["date"])
            problems = validate_plan(plan, fx["transcript"], fx["tickets"], fx["roster"])
            found, missed, extras = score(fx["expected"], plan.actions)
            bad = {i for i, _ in problems}
            invented = sum(1 for _, p in problems if "not an existing ticket" in p)
            required = len(found) + len(missed)

            totals["found"] += len(found)
            totals["required"] += required
            totals["extras"] += len(extras)
            totals["actions"] += len(plan.actions)
            totals["invalid"] += len(bad)
            totals["invented"] += invented
            summary.append(f"| {run} | {fx['name']} | {len(found)}/{required} | {len(extras)} | "
                           f"{len(bad)} of {len(plan.actions)} | {invented} | {secs:.1f} |")
            print(f"run {run} {path.stem}: found {len(found)}/{required}, extras {len(extras)}, invalid {len(bad)}, {secs:.1f}s")

            details += [f"### Run {run}: {fx['name']}", ""]
            for i, a in enumerate(plan.actions):
                tag = "extra" if i in extras else "expected"
                notes = "; ".join(p for j, p in problems if j == i)
                details.append(f"- [{tag}] {describe_action(a)}" + (f" **Problem: {notes}**" if notes else ""))
            for g in missed:
                details.append(f"- [missed] {describe_gold(g)}")
            details.append("")

    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"transcript_to_actions_{args.prompt}.md"
    lines = [
        f"# Transcript to actions: prompt {args.prompt}",
        "",
        f"Run at {datetime.now():%Y-%m-%d %H:%M} with `{args.model}` on Ollama, temperature 0.",
        "",
        f"Found {totals['found']} of {totals['required']} expected actions. "
        f"{totals['extras']} extra actions, {totals['invalid']} of {totals['actions']} actions failed validation, "
        f"{totals['invented']} invented ticket keys.",
        "",
        *summary,
        "",
        "## Actions per meeting",
        "",
        *details,
    ]
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nWrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
