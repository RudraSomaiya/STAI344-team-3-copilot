# Model benchmark: 2026-10-31_openrouter

Prompt `v1`, 8 meetings (2 real, 6 synthetic), temperature 0. Pass = planning recall ≥ 95%, standup recall ≥ 80%, no invented keys, ≤ 5% unparseable, average ≤ 30 s, no errors.

| Model | Group | Planning | Standup | Extras | Failed checks | Invented keys | Unparseable | Errors | Avg s | Max s | JSON mode | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| openrouter nemotron-3.5-super-vl | cloud-openrouter | 100% | 50% | 21 | 16 of 66 | 0 | 0 | 0 | 25.7 | 106.1 | schema | no |
| openrouter dots-3-note-preview | cloud-openrouter | 64% | 11% | 34 | 24 of 53 | 0 | 1 | 0 | 57.0 | 562.2 | schema | no |

## Expected actions found per meeting (all runs summed)

| Model | 2026-10-19 | 2026-10-20 | 2026-10-21 | 2026-10-26 | 2026-10-27 | 2026-10-28 | 2026-10-29 | 2026-10-30 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| openrouter nemotron-3.5-super-vl | 8/8 | 6/6 +2 | 5/12 +8 | 8/8 | 2/10 +8 | 3/6 +3 | 8/8 | 0/0 |
| openrouter dots-3-note-preview | 4/8 +4 | 6/6 | 0/12 +6 | 4/8 +4 | 2/10 +8 | 2/6 +4 | 0/8 +8 | 0/0 |

`+n` = extra actions nobody asked for. Raw replies and every proposed action are in the JSON file next to this one.
