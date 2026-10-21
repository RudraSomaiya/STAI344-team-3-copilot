# Transcript to actions: prompt v2

Run at 2026-10-21 18:40 with `qwen2.5:7b` on Ollama, temperature 0.

Found 15 of 39 expected actions. 18 extra actions, 14 of 36 actions failed validation, 9 invented ticket keys.

| Run | Meeting | Expected found | Extra actions | Failed validation | Invented keys | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Sprint 1 planning, idea shortlist | 0/4 | 0 | 0 of 0 | 0 | 4.0 |
| 1 | Idea decision, Jira copilot chosen | 3/3 | 3 | 3 of 7 | 3 | 26.8 |
| 1 | Standup with status updates and a blocker | 2/6 | 3 | 1 of 5 | 0 | 14.1 |
| 2 | Sprint 1 planning, idea shortlist | 0/4 | 0 | 0 of 0 | 0 | 2.6 |
| 2 | Idea decision, Jira copilot chosen | 3/3 | 3 | 3 of 7 | 3 | 16.8 |
| 2 | Standup with status updates and a blocker | 2/6 | 3 | 2 of 5 | 0 | 13.3 |
| 3 | Sprint 1 planning, idea shortlist | 0/4 | 0 | 0 of 0 | 0 | 2.6 |
| 3 | Idea decision, Jira copilot chosen | 3/3 | 3 | 3 of 7 | 3 | 16.3 |
| 3 | Standup with status updates and a blocker | 2/6 | 3 | 2 of 5 | 0 | 13.7 |

## Actions per meeting

### Run 1: Sprint 1 planning, idea shortlist

- [missed] create Nishi jira/research
- [missed] create Nishi jira/extensive
- [missed] create Rudra gmail/research
- [missed] create Rudra gmail/extensive

### Run 1: Idea decision, Jira copilot chosen

- [expected] create @Nishi Kasat: "Test feasibility and create architecture diagrams for frontend interaction layer"
- [expected] create @Dakshya Hegde: "Test feasibility and create architecture diagrams for backend layer"
- [expected] create @Rudra Somaiya: "Test feasibility and create architecture diagrams for AI/ML layer"
- [expected] create: "Create individual Jira tickets for own work"
- [extra] update PM-10: "Present diagrams and feasibility findings on Thursday's standup" **Problem: PM-10 is not an existing ticket**
- [extra] update PM-10: "Decide on building Jira Board Copilot" **Problem: PM-10 is not an existing ticket**
- [extra] update PM-10: "Assign layers for the Jira Board Copilot project" **Problem: PM-10 is not an existing ticket**

### Run 1: Standup with status updates and a blocker

- [expected] transition PM-39 -> In Review
- [extra] create @Rudra Somaiya: "Start transcript to actions prototype" **Problem: possible duplicate of PM-42**
- [extra] update PM-43: "Backend HLD and LLD diagrams started by Dakshya Hegde"
- [extra] flag_blocker PM-43 (blocker: Model does not run on laptop and needs setup on Google Colab)
- [expected] create @Nishi Kasat: "Prepare slides for Thursday presentation"
- [missed] flag_blocker PM-39
- [missed] transition PM-42 In Progress
- [missed] transition PM-43 In Progress
- [missed] create Nishi frontend/diagram

### Run 2: Sprint 1 planning, idea shortlist

- [missed] create Nishi jira/research
- [missed] create Nishi jira/extensive
- [missed] create Rudra gmail/research
- [missed] create Rudra gmail/extensive

### Run 2: Idea decision, Jira copilot chosen

- [expected] create @Nishi Kasat: "Create architecture diagrams for frontend interaction layer"
- [expected] create @Dakshya Hegde: "Create architecture diagrams for backend layer"
- [expected] create @Rudra Somaiya: "Create architecture diagrams for AI/ML layer"
- [expected] create: "Create Jira tickets for own work"
- [extra] update PM-10: "Present diagrams and feasibility findings" **Problem: PM-10 is not an existing ticket**
- [extra] transition PM-8 -> In Progress **Problem: PM-8 is not an existing ticket**
- [extra] update PM-9 @Rudra Somaiya **Problem: PM-9 is not an existing ticket**

### Run 2: Standup with status updates and a blocker

- [expected] transition PM-39 -> In Review
- [extra] create @Rudra Somaiya: "Start transcript to actions prototype" **Problem: possible duplicate of PM-42**
- [extra] create @Dakshya Hegde: "Start backend HLD + LLD diagrams" **Problem: possible duplicate of PM-43**
- [extra] update PM-43: "Backend HLD + LLD diagrams setup required: Google Colab"
- [expected] create @Nishi Kasat: "Prepare slides for Thursday presentation"
- [missed] flag_blocker PM-39
- [missed] transition PM-42 In Progress
- [missed] transition PM-43 In Progress
- [missed] create Nishi frontend/diagram

### Run 3: Sprint 1 planning, idea shortlist

- [missed] create Nishi jira/research
- [missed] create Nishi jira/extensive
- [missed] create Rudra gmail/research
- [missed] create Rudra gmail/extensive

### Run 3: Idea decision, Jira copilot chosen

- [expected] create @Nishi Kasat: "Create architecture diagrams for frontend interaction layer"
- [expected] create @Dakshya Hegde: "Create architecture diagrams for backend layer"
- [expected] create @Rudra Somaiya: "Create architecture diagrams for AI/ML layer"
- [expected] create: "Create Jira tickets for own work"
- [extra] update PM-10: "Present diagrams and feasibility findings" **Problem: PM-10 is not an existing ticket**
- [extra] transition PM-8 -> In Progress **Problem: PM-8 is not an existing ticket**
- [extra] update PM-9 @Rudra Somaiya **Problem: PM-9 is not an existing ticket**

### Run 3: Standup with status updates and a blocker

- [expected] transition PM-39 -> In Review
- [extra] create @Rudra Somaiya: "Start transcript to actions prototype" **Problem: possible duplicate of PM-42**
- [extra] create @Dakshya Hegde: "Start backend HLD + LLD diagrams" **Problem: possible duplicate of PM-43**
- [extra] update PM-43: "Backend HLD + LLD diagrams setup required: Google Colab"
- [expected] create @Nishi Kasat: "Prepare slides for Thursday presentation"
- [missed] flag_blocker PM-39
- [missed] transition PM-42 In Progress
- [missed] transition PM-43 In Progress
- [missed] create Nishi frontend/diagram
