# Model benchmark: 2026-10-31_laptop-instruct

Prompt `v1`, 8 meetings (2 real, 6 synthetic), temperature 0. Pass = planning recall ≥ 95%, standup recall ≥ 80%, no invented keys, ≤ 5% unparseable, average ≤ 30 s, no errors.

| Model | Group | Planning | Standup | Extras | Failed checks | Invented keys | Unparseable | Errors | Avg s | Max s | JSON mode | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gemma3:4b-it | laptop-instruct | 82% | 28% | 23 | 16 of 65 | 0 | 0 | 0 | 11.9 | 49.5 | schema | no |
| llama3.1:8b-instruct | laptop-instruct | 36% | 28% | 71 | 49 of 98 | 0 | 0 | 0 | 25.3 | 58.5 | schema | no |
| mistral:7b-instruct | laptop-instruct | 73% | 26% | 112 | 88 of 153 | 32 | 0 | 0 | 35.7 | 117.8 | schema | no |
| qwen2.5:7b-instruct | laptop-instruct | 91% | 17% | 36 | 33 of 78 | 0 | 0 | 0 | 12.2 | 18.9 | schema | no |
| qwen3:8b | laptop-instruct | 64% | 17% | 51 | 58 of 88 | 2 | 0 | 0 | 28.5 | 45.2 | schema | no |
| phi4-mini | laptop-instruct | 27% | 15% | 66 | 49 of 86 | 0 | 0 | 0 | 11.4 | 39.9 | schema | no |

## Expected actions found per meeting (all runs summed)

| Model | 2026-10-19 | 2026-10-20 | 2026-10-21 | 2026-10-26 | 2026-10-27 | 2026-10-28 | 2026-10-29 | 2026-10-30 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gemma3:4b-it | 6/12 | 9/9 | 3/18 +8 | 12/12 | 6/15 +3 | 6/9 +3 | 0/12 +6 | 0/0 +3 |
| llama3.1:8b-instruct | 0/12 +6 | 0/9 +26 | 3/18 +15 | 12/12 | 0/15 +15 | 9/9 | 3/12 +9 | 0/0 |
| mistral:7b-instruct | 12/12 +3 | 0/9 +54 | 1/18 +17 | 12/12 +3 | 4/15 +17 | 6/9 | 3/12 +9 | 0/0 +9 |
| qwen2.5:7b-instruct | 9/12 | 9/9 | 0/18 +12 | 12/12 | 3/15 +9 | 6/9 +3 | 0/12 +12 | 0/0 |
| qwen3:8b | 12/12 | 9/9 | 3/18 +8 | 0/12 +18 | 3/15 +7 | 3/9 +6 | 0/12 +12 | 0/0 |
| phi4-mini | 0/12 +12 | 9/9 +6 | 6/18 +9 | 0/12 +12 | 0/15 +11 | 2/9 +7 | 0/12 +6 | 0/0 +3 |

`+n` = extra actions nobody asked for. Raw replies and every proposed action are in the JSON file next to this one.
