# PM-39 results: Jira MCP tool calling

Run at 2026-10-31 19:28. Model `groq:openai/gpt-oss-120b`, server `mcp-atlassian`, test project `TEST`, system prompt `v2`.

| Run | Scenario | Pass | Issue | Tool calls | Made-up keys | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | create | yes | TEST-18 | jira_create_issue | - | 3.2 |
| 1 | update | yes | TEST-18 | jira_update_issue | - | 2.7 |
| 1 | transition | yes | TEST-18 -> Done | jira_get_transitions, jira_transition_issue | - | 5.1 |
| 1 | search | yes | TEST-18 | jira_search | - | 1.8 |
| 2 | create | yes | TEST-19 | jira_create_issue | - | 2.8 |
| 2 | update | yes | TEST-19 | jira_update_issue | - | 2.6 |
| 2 | transition | yes | TEST-19 -> Done | jira_get_transitions, jira_transition_issue | - | 4.4 |
| 2 | search | yes | TEST-19 | jira_search | - | 2.6 |

Passed 8 of 8 scenario runs.

## Model answers and failed calls

- Run 1 create: TEST-18
- Run 1 update: TEST-18
- Run 1 transition: TEST-18
- Run 1 search: TEST-18
    - `jira_search` {"fields": "summary,key", "jql": "project = TEST AND summary ~ \"login and signup page\"", "limit": 10} -> {
  "total": -1,
  "start_at": 0,
  "max_results": 10,
  "issues": [
    {
      "id": "10163",
      "key": "TEST-18",
      "summary": "PM-39 MCP test run 1 192347: build login and signup page",
   
- Run 2 create: TEST-19
- Run 2 update: TEST-19
- Run 2 transition: TEST-19
- Run 2 search: TEST-19
    - `jira_search` {"fields": "summary,key", "jql": "project = TEST AND summary ~ \"login and signup page\"", "limit": 10} -> {
  "total": -1,
  "start_at": 0,
  "max_results": 10,
  "issues": [
    {
      "id": "10164",
      "key": "TEST-19",
      "summary": "PM-39 MCP test run 2 192603: build login and signup page",
   
