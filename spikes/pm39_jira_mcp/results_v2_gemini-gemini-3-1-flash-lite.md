# PM-39 results: Jira MCP tool calling

Run at 2026-10-31 19:28. Model `gemini:gemini-3.1-flash-lite`, server `mcp-atlassian`, test project `TEST`, system prompt `v2`.

| Run | Scenario | Pass | Issue | Tool calls | Made-up keys | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | create | yes | TEST-16 | jira_create_issue | - | 4.3 |
| 1 | update | yes | TEST-16 | jira_update_issue | - | 13.7 |
| 1 | transition | yes | TEST-16 -> Done | jira_get_transitions, jira_transition_issue | - | 17.4 |
| 1 | search | yes | TEST-16 | jira_search | - | 16.8 |
| 2 | create | yes | TEST-17 | jira_create_issue | - | 10.5 |
| 2 | update | yes | TEST-17 | jira_update_issue | - | 141.0 |
| 2 | transition | yes | TEST-17 -> Done | jira_get_transitions, jira_transition_issue | - | 143.9 |
| 2 | search | yes | TEST-17 | jira_search | - | 32.1 |

Passed 8 of 8 scenario runs.

## Model answers and failed calls

- Run 1 create: I have created the task TEST-16.
- Run 1 update: I have renamed issue TEST-16.
- Run 1 transition: I have moved TEST-16 to Done.
- Run 1 search: The issue key for "PM-39 MCP test run 1 192041: build login and signup page" is TEST-16.
    - `jira_search` {"jql": "project = TEST AND summary ~ \"login and signup page\""} -> {
  "total": -1,
  "start_at": 0,
  "max_results": 10,
  "issues": [
    {
      "id": "10161",
      "key": "TEST-16",
      "summary": "PM-39 MCP test run 1 192041: build login and signup page",
   
- Run 2 create: I have created the task TEST-17.
- Run 2 update: I have renamed issue TEST-17.
- Run 2 transition: I have moved TEST-17 to Done.
- Run 2 search: The issue for the "login and signup page" from PM-39 MCP test run 2 192152 is TEST-17.
    - `jira_search` {"jql": "project = TEST AND summary ~ \"login and signup page\""} -> {
  "total": -1,
  "start_at": 0,
  "max_results": 10,
  "issues": [
    {
      "id": "10164",
      "key": "TEST-19",
      "summary": "PM-39 MCP test run 2 192603: build login and signup page",
   
