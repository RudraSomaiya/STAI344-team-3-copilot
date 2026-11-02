# Model benchmark: 2026-10-31_gemini-rerun

Prompt `v1`, 8 meetings (2 real, 6 synthetic), temperature 0. Pass = planning recall ≥ 95%, standup recall ≥ 80%, no invented keys, ≤ 5% unparseable, average ≤ 30 s, no errors.

| Model | Group | Planning | Standup | Extras | Failed checks | Invented keys | Unparseable | Errors | Avg s | Max s | JSON mode | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gemini-3.5-flash | cloud-gemini | 100% | - | 0 | 0 of 4 | 0 | 0 | 3 | 37.7 | 37.7 | schema | no |
| gemini-3.8-flash | cloud-gemini | - | - | 0 | 0 of 0 | 0 | 0 | 3 | - | - | - | no |

## Expected actions found per meeting (all runs summed)

| Model | 2026-10-19 | 2026-10-20 | 2026-10-21 | 2026-10-26 |
| --- | --- | --- | --- | --- |
| gemini-3.5-flash | 4/4 | - | - | - |
| gemini-3.8-flash | - | - | - | - |

`+n` = extra actions nobody asked for. Raw replies and every proposed action are in the JSON file next to this one.
