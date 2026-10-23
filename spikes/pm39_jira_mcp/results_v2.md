# PM-39 results: Jira MCP tool calling

Run at 2026-10-21 13:06. Model `qwen2.5:7b` on Ollama, server `mcp-atlassian`, test project `TEST`, system prompt `v2`.

| Run | Scenario | Pass | Issue | Tool calls | Made-up keys | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | create | yes | TEST-6 | jira_create_issue | - | 7.1 |
| 1 | update | yes | TEST-6 | jira_update_issue | - | 4.6 |
| 1 | transition | yes | TEST-6 -> Done | jira_get_transitions, jira_transition_issue | - | 6.5 |
| 1 | search | NO | TEST-6 | jira_search | - | 3.3 |
| 2 | create | yes | TEST-7 | jira_create_issue | - | 5.2 |
| 2 | update | yes | TEST-7 | jira_update_issue | - | 4.8 |
| 2 | transition | yes | TEST-7 -> Done | jira_get_transitions, jira_transition_issue | - | 6.1 |
| 2 | search | NO | TEST-7 | jira_search | - | 3.3 |
| 3 | create | yes | TEST-8 | jira_create_issue | - | 5.1 |
| 3 | update | yes | TEST-8 | jira_update_issue | - | 4.5 |
| 3 | transition | yes | TEST-8 -> Done | jira_get_transitions, jira_transition_issue | - | 6.0 |
| 3 | search | NO | TEST-8 | jira_search | - | 3.3 |

Passed 9 of 12 scenario runs.

## Model answers and failed calls

- Run 1 create: TEST-6
- Run 1 update: TEST-6
- Run 1 transition: TEST-6
- Run 1 search: No issues found matching the criteria.
- Run 2 create: TEST-7
- Run 2 update: TEST-7
- Run 2 transition: TEST-7
- Run 2 search: No issues found matching the criteria.
- Run 3 create: TEST-8
- Run 3 update: TEST-8
- Run 3 transition: TEST-8
- Run 3 search: No issues found matching the criteria.
