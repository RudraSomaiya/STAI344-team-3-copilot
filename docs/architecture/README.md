# AI/ML layer: high-level and low-level design (PM-40)

The copilot reads meeting notes, proposes Jira changes, and applies only the ones a person approves. The AI/ML layer extracts actions with a local model and checks them in code; ticket matching moves out of the model because PM-39 and PM-42 showed it reasons poorly about the board.

## High-level design

![The four parts](../../assets/jira-board-copilot-illustrations/02-copilot-parts.png)

![Nothing reaches Jira until a person approves it](../../assets/jira-board-copilot-illustrations/03-approval-gate.png)

The exact version:

![High-level design](hld.png)

| Part | Owner | Job |
| --- | --- | --- |
| Frontend | Nishi | Paste notes; review screen to approve, edit or reject each action |
| Copilot API | Dakshya | `/plan` and `/apply`; holds one review session per meeting; talks to the Jira MCP server |
| AI/ML layer | Rudra | Extract, match, build and validate actions; prompts and evals |
| Jira MCP server | Atlassian / `mcp-atlassian` | The only path to Jira, limited to 6 tools |

## Low-level design

![The model guesses; code checks every guess](../../assets/jira-board-copilot-illustrations/04-model-proposes-code-decides.png)

The exact version:

![Low-level design](lld.png)

## Interface between the API and the AI/ML layer

`/plan` sends the AI/ML layer:

```json
{
  "transcript": "Standup, Wednesday 21 October ...",
  "roster": ["Nishi Kasat", "Dakshya Hegde", "Rudra Somaiya", "Arya"],
  "tickets": [{"key": "PM-42", "status": "To Do", "summary": "Transcript to actions prototype", "assignee": "Rudra Somaiya"}]
}
```

and gets back:

```json
{
  "actions": [
    {"evidence": "Today I'm starting the transcript to actions prototype.", "type": "transition", "issue_key": "PM-42", "target_status": "In Progress"}
  ],
  "problems": [
    {"action": {"evidence": "...", "type": "update", "issue_key": "PM-10", "summary": "..."}, "reason": "PM-10 is not an existing ticket"}
  ]
}
```

`actions` passed every check. `problems` holds each rejected action with its reason, so the review screen can show why it was dropped.

`/apply` receives only the actions the person approved, in the same `Action` shape. Field meanings are in the schema card of the LLD and in [`core/actions.py`](../../core/actions.py).

## Decisions and why

| Decision | Why |
| --- | --- |
| The model proposes; a person approves every change | Validation catches invented keys and duplicates, but not wrong-but-valid actions (PM-42) |
| Ticket matching and status words are handled in code | The model wrote invalid JQL (PM-39) and turned "starting X" into duplicate tickets (PM-42) |
| Output is forced into a JSON schema | Ollama's `format` option makes every reply parseable |
| Every action carries an evidence quote | We can check it against the notes and show it on the review screen |
| Local `qwen2.5:7b` for now | Free, private, runs on a 6 GB GPU; compare one larger model before the final choice |
| Only 6 MCP tools, one project, read-back after writes | Limits the damage a wrong action can do (PM-39) |

## Built vs planned

Built and tested: Extract, Validate, the eval harness (PM-42) and the MCP executor pattern (PM-39 spike). Planned: Match, Build, failure handling, and wiring the executor into the API.

## Updating the diagrams

Edit `hld.svg` or `lld.svg`, then re-export the PNGs with Edge from the repo root (PowerShell):

```bash
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless=new --hide-scrollbars --force-device-scale-factor=2 --window-size=1000,940 --screenshot="$PWD\docs\architecture\hld.png" "file:///$PWD/docs/architecture/hld.svg"
```

Use `--window-size=900,1200` and `lld` for the low-level design.
