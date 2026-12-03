# Model benchmark: 2026-12-03_prompt_v4_reference

Prompt `v4`, 8 meetings (2 real, 6 synthetic), temperature 0. Pass = planning recall ≥ 95%, standup recall ≥ 80%, no invented keys, ≤ 5% unparseable, average ≤ 30 s, no errors.

| Model | Group | Planning | Standup | Extras | Failed checks | Invented keys | Unparseable | Errors | Avg s | Max s | JSON mode | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| groq qwen3.8-27b (preview) | cloud-groq | 100% | 96% | 3 | 2 of 40 | 0 | 0 | 0 | 1.3 | 2.3 | json | yes |

## Expected actions found per meeting (all runs summed)

| Model | 2026-10-19 | 2026-10-20 | 2026-10-21 | 2026-10-26 | 2026-10-27 | 2026-10-28 | 2026-10-29 | 2026-10-30 | 2026-12-01 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| groq qwen3.8-27b (preview) | 4/4 | 3/3 | 5/6 | 4/4 | 5/5 +2 | 3/3 +1 | 4/4 | 0/0 | 6/6 |

`+n` = extra actions nobody asked for. Raw replies and every proposed action are in the JSON file next to this one.
