# Transcript to actions: prompt v3

Run at 2026-10-21 18:42 with `qwen2.5:7b` on Ollama, temperature 0.

Found 15 of 39 expected actions. 15 extra actions, 9 of 36 actions failed validation, 3 invented ticket keys.

| Run | Meeting | Expected found | Extra actions | Failed validation | Invented keys | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Sprint 1 planning, idea shortlist | 0/4 | 0 | 0 of 0 | 0 | 3.6 |
| 1 | Idea decision, Jira copilot chosen | 3/3 | 1 | 1 of 6 | 1 | 16.6 |
| 1 | Standup with status updates and a blocker | 2/6 | 4 | 2 of 6 | 0 | 15.2 |
| 2 | Sprint 1 planning, idea shortlist | 0/4 | 0 | 0 of 0 | 0 | 2.6 |
| 2 | Idea decision, Jira copilot chosen | 3/3 | 1 | 1 of 6 | 1 | 15.8 |
| 2 | Standup with status updates and a blocker | 2/6 | 4 | 2 of 6 | 0 | 14.9 |
| 3 | Sprint 1 planning, idea shortlist | 0/4 | 0 | 0 of 0 | 0 | 2.6 |
| 3 | Idea decision, Jira copilot chosen | 3/3 | 1 | 1 of 6 | 1 | 16.1 |
| 3 | Standup with status updates and a blocker | 2/6 | 4 | 2 of 6 | 0 | 15.5 |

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
- [expected] create: "Present diagrams and feasibility findings in the long discussion"
- [extra] update EX-13: "Decided to build Jira Board Copilot over Gmail Copilot" **Problem: EX-13 is not an existing ticket**

### Run 1: Standup with status updates and a blocker

- [expected] transition PM-39 -> In Review
- [extra] create @Rudra Somaiya: "Start transcript to actions prototype" **Problem: possible duplicate of PM-42**
- [extra] create @Rudra Somaiya: "Create AI/ML layer HLD + LLD diagrams" **Problem: possible duplicate of PM-40**
- [expected] transition PM-43 -> In Progress
- [extra] update PM-43: "Backend HLD and LLD diagrams require setting up Google Colab for the model to run"
- [extra] create: "Prepare slides for Thursday presentation"
- [missed] flag_blocker PM-39
- [missed] transition PM-42 In Progress
- [missed] create Nishi frontend/diagram
- [missed] create Nishi slides

### Run 2: Sprint 1 planning, idea shortlist

- [missed] create Nishi jira/research
- [missed] create Nishi jira/extensive
- [missed] create Rudra gmail/research
- [missed] create Rudra gmail/extensive

### Run 2: Idea decision, Jira copilot chosen

- [expected] create @Nishi Kasat: "Test feasibility and create architecture diagrams for frontend interaction layer"
- [expected] create @Dakshya Hegde: "Test feasibility and create architecture diagrams for backend layer"
- [expected] create @Rudra Somaiya: "Test feasibility and create architecture diagrams for AI/ML layer"
- [expected] create: "Create individual Jira tickets for own work"
- [expected] create: "Present diagrams and feasibility findings in the long discussion"
- [extra] update EX-13: "Decided to build Jira Board Copilot over Gmail Copilot" **Problem: EX-13 is not an existing ticket**

### Run 2: Standup with status updates and a blocker

- [expected] transition PM-39 -> In Review
- [extra] create @Rudra Somaiya: "Start transcript to actions prototype" **Problem: possible duplicate of PM-42**
- [extra] create @Rudra Somaiya: "Create AI/ML layer HLD + LLD diagrams" **Problem: possible duplicate of PM-40**
- [expected] transition PM-43 -> In Progress
- [extra] update PM-43: "Backend HLD and LLD diagrams require setting up Google Colab for the model to run"
- [extra] create: "Prepare slides for Thursday presentation"
- [missed] flag_blocker PM-39
- [missed] transition PM-42 In Progress
- [missed] create Nishi frontend/diagram
- [missed] create Nishi slides

### Run 3: Sprint 1 planning, idea shortlist

- [missed] create Nishi jira/research
- [missed] create Nishi jira/extensive
- [missed] create Rudra gmail/research
- [missed] create Rudra gmail/extensive

### Run 3: Idea decision, Jira copilot chosen

- [expected] create @Nishi Kasat: "Test feasibility and create architecture diagrams for frontend interaction layer"
- [expected] create @Dakshya Hegde: "Test feasibility and create architecture diagrams for backend layer"
- [expected] create @Rudra Somaiya: "Test feasibility and create architecture diagrams for AI/ML layer"
- [expected] create: "Create individual Jira tickets for own work"
- [expected] create: "Present diagrams and feasibility findings in the long discussion"
- [extra] update EX-13: "Decided to build Jira Board Copilot over Gmail Copilot" **Problem: EX-13 is not an existing ticket**

### Run 3: Standup with status updates and a blocker

- [expected] transition PM-39 -> In Review
- [extra] create @Rudra Somaiya: "Start transcript to actions prototype" **Problem: possible duplicate of PM-42**
- [extra] create @Rudra Somaiya: "Create AI/ML layer HLD + LLD diagrams" **Problem: possible duplicate of PM-40**
- [expected] transition PM-43 -> In Progress
- [extra] update PM-43: "Backend HLD and LLD diagrams require setting up Google Colab for the model to run"
- [extra] create: "Prepare slides for Thursday presentation"
- [missed] flag_blocker PM-39
- [missed] transition PM-42 In Progress
- [missed] create Nishi frontend/diagram
- [missed] create Nishi slides
