"""Compare models on the meeting-notes-to-actions task (PM-68).

Every model gets the same prompt and the same 8 meetings, and is scored like run_actions_eval.py.
Results merge into evals/results/benchmark/<date>.json, so cloud and laptop models can run in
separate sessions; the Markdown summary next to it is rebuilt after every model.

From the repo root:
    python evals/benchmark_models.py                      # every enabled model
    python evals/benchmark_models.py --group cloud-groq   # one group
    python evals/benchmark_models.py --only gemini-2.5    # names containing this text
    python evals/benchmark_models.py --only qwen2.5 --runs 1 --meetings 1   # quick smoke test
    python evals/benchmark_models.py --list-openrouter-free
    python evals/benchmark_models.py --combine 2026-10-31_groq 2026-10-31_gemini --out 2026-10-31_all
"""

import argparse
import json
import statistics
import sys
from datetime import date
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))
from core.actions import extract_actions_detailed, validate_plan  # noqa: E402
from core.llm import LLMError  # noqa: E402
from evals.run_actions_eval import FIXTURES, score  # noqa: E402

OUT_DIR = ROOT / "evals" / "results" / "benchmark"
# Fixture meeting kinds -> PRD 7.4 meeting_type (used by prompt v5, ignored by v1 to v4)
MEETING_TYPE = {"planning": "sprint_planning", "standup": "standup"}
MAX_CONSECUTIVE_ERRORS = 3

# Pass criteria, fixed before any run (see docs/model-study.md).
PASS = {"planning_recall": 0.95, "standup_recall": 0.80, "invented_keys": 0, "unparseable_rate": 0.05, "avg_seconds": 30}


def list_openrouter_free():
    models = requests.get("https://openrouter.ai/api/v1/models", timeout=30).json()["data"]
    free = [m for m in models if m["id"].endswith(":free")]
    print(f"{len(free)} free models. structured = supports response_format/structured_outputs\n")
    for m in sorted(free, key=lambda m: m["id"]):
        params = set(m.get("supported_parameters") or [])
        structured = "structured" if {"structured_outputs", "response_format"} & params else "-"
        print(f"{m['id']:60} ctx {m.get('context_length', '?'):>7}  {structured}")


def run_model(cfg, fixtures, runs, prompt):
    """Run one model over every meeting `runs` times and return its raw records."""
    records, consecutive_errors = [], 0
    for run in range(1, runs + 1):
        for path, fx in fixtures:
            rec = {"run": run, "meeting": path.stem, "kind": fx["kind"], "type": fx["meeting"]}
            try:
                out = extract_actions_detailed(fx["transcript"], fx["tickets"], fx["roster"], model=cfg["spec"],
                                               prompt_version=prompt, today=fx["date"],
                                               meeting_type=MEETING_TYPE.get(fx["meeting"]),
                                               structured=cfg.get("structured", "schema"), extra=cfg.get("extra"))
            except LLMError as e:
                rec["error"] = str(e)
                records.append(rec)
                consecutive_errors += 1
                print(f"  run {run} {path.stem}: ERROR {str(e)[:120]}")
                if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                    print(f"  stopping {cfg['name']}: {MAX_CONSECUTIVE_ERRORS} errors in a row")
                    return records
                continue
            consecutive_errors = 0
            required = [g for g in fx["expected"] if not g.get("optional")]
            rec.update(seconds=round(out["seconds"], 2), mode=out["mode"], raw=out["raw"][:2000])
            if out["error"]:
                rec.update(unparseable=True, found=0, required=len(required), extras=0, actions=0, failed_checks=0, invented=0)
            else:
                actions = out["plan"].actions
                problems = validate_plan(out["plan"], fx["transcript"], fx["tickets"], fx["roster"])
                found, missed, extras = score(fx["expected"], actions)
                rec.update(unparseable=False, found=len(found), required=len(found) + len(missed), extras=len(extras),
                           actions=len(actions), failed_checks=len({i for i, _ in problems}),
                           invented=sum(1 for _, p in problems if "not an existing ticket" in p),
                           proposed=[a.model_dump(exclude_none=True) for a in actions])
            print(f"  run {run} {path.stem}: found {rec['found']}/{rec['required']}, extras {rec['extras']}, "
                  f"{'UNPARSEABLE, ' if rec['unparseable'] else ''}{rec['seconds']:.1f}s")
            records.append(rec)
    return records


def summarize(records):
    ok = [r for r in records if "error" not in r]

    def recall(kind):
        rows = [r for r in ok if r["type"] == kind]
        req = sum(r["required"] for r in rows)
        return sum(r["found"] for r in rows) / req if req else None

    secs = [r["seconds"] for r in ok]
    s = {
        "calls": len(records),
        "errors": len(records) - len(ok),
        "planning_recall": recall("planning"),
        "standup_recall": recall("standup"),
        "extras": sum(r["extras"] for r in ok),
        "actions": sum(r["actions"] for r in ok),
        "failed_checks": sum(r["failed_checks"] for r in ok),
        "invented_keys": sum(r["invented"] for r in ok),
        "unparseable": sum(1 for r in ok if r["unparseable"]),
        "avg_seconds": round(statistics.mean(secs), 1) if secs else None,
        "max_seconds": round(max(secs), 1) if secs else None,
        "modes": sorted({r["mode"] for r in ok}),
    }
    s["unparseable_rate"] = s["unparseable"] / len(ok) if ok else None
    complete = ok and s["errors"] == 0
    s["passes"] = bool(complete
                       and s["planning_recall"] is not None and s["planning_recall"] >= PASS["planning_recall"]
                       and s["standup_recall"] is not None and s["standup_recall"] >= PASS["standup_recall"]
                       and s["invented_keys"] <= PASS["invented_keys"]
                       and s["unparseable_rate"] <= PASS["unparseable_rate"]
                       and s["avg_seconds"] <= PASS["avg_seconds"])
    return s


def pct(x):
    return "-" if x is None else f"{x:.0%}"


def write_markdown(results, path, prompt):
    rows = sorted(results.values(), key=lambda r: (not r["summary"]["passes"], -(r["summary"]["standup_recall"] or 0),
                                                   -(r["summary"]["planning_recall"] or 0), r["summary"]["avg_seconds"] or 1e9))
    meetings = sorted({rec["meeting"] for r in rows for rec in r["records"]})
    lines = [
        f"# Model benchmark: {path.stem}",
        "",
        f"Prompt `{prompt}`, 8 meetings (2 real, 6 synthetic), temperature 0. Pass = planning recall ≥ 95%, "
        "standup recall ≥ 80%, no invented keys, ≤ 5% unparseable, average ≤ 30 s, no errors.",
        "",
        "| Model | Group | Planning | Standup | Extras | Failed checks | Invented keys | Unparseable | Errors | Avg s | Max s | JSON mode | Pass |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        s = r["summary"]
        lines.append(f"| {r['name']} | {r['group']} | {pct(s['planning_recall'])} | {pct(s['standup_recall'])} | {s['extras']} | "
                     f"{s['failed_checks']} of {s['actions']} | {s['invented_keys']} | {s['unparseable']} | {s['errors']} | "
                     f"{s['avg_seconds'] if s['avg_seconds'] is not None else '-'} | {s['max_seconds'] if s['max_seconds'] is not None else '-'} | "
                     f"{', '.join(s['modes']) or '-'} | {'yes' if s['passes'] else 'no'} |")
    lines += ["", "## Expected actions found per meeting (all runs summed)", "",
              "| Model | " + " | ".join(m[:10] for m in meetings) + " |",
              "| --- |" + " --- |" * len(meetings)]
    for r in rows:
        cells = []
        for m in meetings:
            recs = [x for x in r["records"] if x["meeting"] == m and "error" not in x]
            if not recs:
                cells.append("-")
                continue
            found, req, extra = sum(x["found"] for x in recs), sum(x["required"] for x in recs), sum(x["extras"] for x in recs)
            cells.append(f"{found}/{req}" + (f" +{extra}" if extra else ""))
        lines.append(f"| {r['name']} | " + " | ".join(cells) + " |")
    lines += ["", "`+n` = extra actions nobody asked for. Raw replies and every proposed action are in the JSON file next to this one.", ""]
    path.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", default=str(ROOT / "evals" / "models.yaml"))
    parser.add_argument("--only", action="append", default=[], help="run models whose name contains this text")
    parser.add_argument("--group", action="append", default=[])
    parser.add_argument("--runs", type=int, help="override runs per meeting")
    parser.add_argument("--meetings", type=int, help="use only the first N meetings (smoke tests)")
    parser.add_argument("--prompt", default="v1")
    parser.add_argument("--out", help="results file name (default: today's date)")
    parser.add_argument("--list-openrouter-free", action="store_true")
    parser.add_argument("--combine", nargs="+", metavar="NAME",
                        help="merge earlier result files (names without .json) into --out instead of running models")
    args = parser.parse_args()

    if args.list_openrouter_free:
        return list_openrouter_free()
    if args.combine:
        merged = {}
        for name in args.combine:
            merged.update(json.loads((OUT_DIR / f"{name}.json").read_text(encoding="utf-8")))
        out = OUT_DIR / f"{args.out or date.today().isoformat()}.json"
        out.write_text(json.dumps(merged, indent=1, ensure_ascii=False), encoding="utf-8")
        write_markdown(merged, out, args.prompt)
        return print(f"Combined {len(merged)} models into {out.relative_to(ROOT)} and {out.with_suffix('.md').relative_to(ROOT)}")

    models = [m for m in yaml.safe_load(Path(args.models).read_text(encoding="utf-8"))["models"] if m.get("enabled", True)]
    if args.only:
        models = [m for m in models if any(o.lower() in m["name"].lower() for o in args.only)]
    if args.group:
        models = [m for m in models if m["group"] in args.group]
    if not models:
        sys.exit("No models matched.")

    fixtures = [(p, yaml.safe_load(p.read_text(encoding="utf-8"))) for p in sorted(FIXTURES.glob("*.yaml"))]
    if args.meetings:
        fixtures = fixtures[:args.meetings]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{args.out or date.today().isoformat()}.json"
    results = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}

    for cfg in models:
        runs = args.runs or cfg.get("runs", 3)
        print(f"\n== {cfg['name']} ({cfg['spec']}), {runs} run(s) x {len(fixtures)} meetings")
        records = run_model(cfg, fixtures, runs, args.prompt)
        results[cfg["name"]] = {"name": cfg["name"], "spec": cfg["spec"], "group": cfg["group"], "prompt": args.prompt,
                                "runs": runs, "meetings": len(fixtures), "summary": summarize(records), "records": records}
        out.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
        write_markdown(results, out, args.prompt)
        s = results[cfg["name"]]["summary"]
        print(f"  => planning {pct(s['planning_recall'])}, standup {pct(s['standup_recall'])}, invented {s['invented_keys']}, "
              f"unparseable {s['unparseable']}, avg {s['avg_seconds']}s, pass: {s['passes']}")
    print(f"\nWrote {out.relative_to(ROOT)} and {out.with_suffix('.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
