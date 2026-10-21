# PM-42: Transcript to actions prototype

A local 7B model can pull owner-assigned tasks out of meeting notes, but it cannot reliably turn standup updates into ticket changes. The code-side checks catch structural mistakes (invented keys, duplicates, missing fields) but not wrong-but-valid actions, so a person must approve every action before it reaches Jira.

## What was built

| File | What it does |
| --- | --- |
| `core/actions.py` | The action schema (create, update, transition, flag_blocker), the call to Ollama with the schema enforced, and `validate_plan`, which rejects invented keys, duplicates, no-op transitions, people outside the team and evidence quotes that are not in the notes. |
| `prompts/transcript_to_actions_v1.yaml` to `_v3.yaml` | Three prompt versions. Each file says what it changed and why. |
| `evals/data/meetings/*.yaml` | Test input: our real 19 Oct and 20 Oct meeting summaries, and one synthetic standup built from the board on 21 Oct (the real summaries have no status updates or blockers). Each lists the actions a careful person would take. |
| `evals/run_actions_eval.py` | Runs every meeting through a prompt, validates and scores the output, writes `evals/results/transcript_to_actions_<prompt>.md`. |
| `evals/test_actions_validation.py` | 8 pytest tests for the validation rules. No model needed. |

Run it from the repo root with Ollama running:

```bash
python evals/run_actions_eval.py --prompt v1 --runs 3
python -m pytest evals/test_actions_validation.py
```

## Results

`qwen2.5:7b` on Ollama, temperature 0, 3 runs per prompt, 21 Oct 2026. Expected actions found, summed over 3 runs:

| Meeting | Prompt v1 | Prompt v2 | Prompt v3 |
| --- | --- | --- | --- |
| Sprint 1 planning, 19 Oct (real, 4 tasks) | 12/12 | 0/12 | 0/12 |
| Idea decision, 20 Oct (real, 3 tasks) | 9/9 | 9/9 | 9/9 |
| Standup, synthetic (4 status changes, 2 new tasks) | 0/18 | 6/18 | 6/18 |
| Extra actions nobody asked for | 12 | 18 | 15 |
| Actions that failed validation | 12 of 36 | 14 of 36 | 9 of 36 |
| Invented ticket keys | 0 | 9 | 3 |
| Seconds per meeting | 13 to 19 | 3 to 27 | 3 to 17 |

Full action lists per run are in `evals/results/`.

## What we learned

- Extracting tasks with owners works. Prompt v1 found every Next Steps item in both real meetings in all 3 runs, with the right assignee.
- Status updates do not work yet. With v1 the model produced broken standup actions (creates that point at existing tickets, transitions with no status). v2 and v3 fixed some of that, but "I'm starting the prototype" still became a new ticket instead of moving PM-42 to In Progress.
- Fixing one meeting broke another. v2 and v3 added a worked example; standups improved, and the planning meeting started returning no actions at all. We don't know why yet.
- Examples leak. v2's example used PM-7 and PM-9, and the model invented PM-10. v3 switched to EX- keys and said never to use them; the model still invented EX-13 once per run.
- Temperature 0 is not fully repeatable. Before the 3-run comparison, a single v1 run found 1 of 4 planning tasks; the next 3 runs found 4 of 4. Evals need several runs.
- Validation catches structure, not meaning. It stopped every invented key, duplicate create and missing field. It let through "create: Prepare slides" with no owner and an "update" that rewrote PM-43's title into a status note. Those are only caught by a person.

## Recommendations for the AI/ML design (PM-40)

1. Split the work. The model does what it is good at: list each item with who, what, and the status words used ("finished", "starting", "blocked"). Our code matches items to existing tickets and maps status words to transitions. This is the same lesson as PM-39, where the model could call tools but could not write JQL.
2. Keep `validate_plan` between the model and Jira, and add a review screen where a person approves each action.
3. Run every prompt change through `run_actions_eval.py` with at least 3 runs, and add real standup transcripts to `evals/data/meetings/` as soon as we record any.
4. Compare one larger model (through an API or Colab) against `qwen2.5:7b` before committing to local-only.

The code defaults to prompt v1 for now: it is the only version with no invented keys and perfect recall on the real meetings.
