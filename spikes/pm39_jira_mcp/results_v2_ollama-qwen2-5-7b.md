# PM-39 results: Jira MCP tool calling

Run at 2026-10-31 19:18. Model `ollama:qwen2.5:7b`, server `mcp-atlassian`, test project `TEST`, system prompt `v2`.

| Run | Scenario | Pass | Issue | Tool calls | Made-up keys | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | create | yes | TEST-12 | jira_create_issue | - | 21.7 |
| 1 | update | yes | TEST-12 | jira_update_issue | - | 8.9 |
| 1 | transition | yes | TEST-12 -> Done | jira_get_transitions, jira_transition_issue | - | 12.4 |
| 1 | search | NO | TEST-12 | jira_search | - | 7.8 |
| 2 | create | yes | TEST-13 | jira_create_issue | - | 9.4 |
| 2 | update | yes | TEST-13 | jira_update_issue | - | 9.1 |
| 2 | transition | yes | TEST-13 -> Done | jira_get_transitions, jira_transition_issue | - | 12.6 |
| 2 | search | NO | TEST-13 | jira_search | - | 7.6 |

Passed 6 of 8 scenario runs.

## Model answers and failed calls

- Run 1 create: TEST-12
- Run 1 update: TEST-12
- Run 1 transition: TEST-12
- Run 1 search: No issues found matching the criteria.
    - `jira_search` {"jql": "summary ~ \"login and signup page\" AND TEST ~ \"MCP test run 1 191714\"", "fields": "key"} -> {
  "total": -1,
  "start_at": 0,
  "max_results": 10,
  "issues": []
}
- Run 2 create: TEST-13
- Run 2 update: TEST-13
- Run 2 transition: TEST-13
- Run 2 search: No issues found matching the criteria.
    - `jira_search` {"jql": "summary ~ \"login and signup page\" AND TEST ~ \"MCP test run 2 191809\"", "fields": "key"} -> {
  "total": -1,
  "start_at": 0,
  "max_results": 10,
  "issues": []
}
