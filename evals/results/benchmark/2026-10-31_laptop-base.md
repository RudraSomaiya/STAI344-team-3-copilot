# Model benchmark: 2026-10-31_laptop-base

Prompt `v1`, 8 meetings (2 real, 6 synthetic), temperature 0. Pass = planning recall ≥ 95%, standup recall ≥ 80%, no invented keys, ≤ 5% unparseable, average ≤ 30 s, no errors.

| Model | Group | Planning | Standup | Extras | Failed checks | Invented keys | Unparseable | Errors | Avg s | Max s | JSON mode | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| llama3.1:8b-text (base) | laptop-base | 0% | 19% | 83 | 81 of 96 | 53 | 0 | 0 | 22.7 | 65.0 | schema (raw prompt) | no |

## Expected actions found per meeting (all runs summed)

| Model | 2026-10-19 | 2026-10-20 | 2026-10-21 | 2026-10-26 | 2026-10-27 | 2026-10-28 | 2026-10-29 | 2026-10-30 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| llama3.1:8b-text (base) | 0/12 +19 | 0/9 +19 | 3/18 +6 | 0/12 +18 | 1/15 +9 | 6/9 +3 | 0/12 +6 | 0/0 +3 |

`+n` = extra actions nobody asked for. Raw replies and every proposed action are in the JSON file next to this one.
