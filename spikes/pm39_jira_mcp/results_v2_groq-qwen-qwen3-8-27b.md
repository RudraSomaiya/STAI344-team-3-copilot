# PM-39 results: Jira MCP tool calling

Run at 2026-10-31 19:18. Model `groq:qwen/qwen3.8-27b`, server `mcp-atlassian`, test project `TEST`, system prompt `v2`.

| Run | Scenario | Pass | Issue | Tool calls | Made-up keys | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | create | yes | TEST-10 | jira_create_issue | - | 4.2 |
| 1 | update | yes | TEST-10 | jira_update_issue | - | 2.7 |
| 1 | transition | yes | TEST-10 -> Done | jira_get_transitions, jira_transition_issue | - | 4.5 |
| 1 | search | yes | TEST-10 | jira_search | - | 1.7 |
| 2 | create | yes | TEST-11 | jira_create_issue (failed), jira_create_issue | - | 14.8 |
| 2 | update | yes | TEST-11 | jira_update_issue | - | 2.7 |
| 2 | transition | yes | TEST-11 -> Done | jira_get_transitions, jira_transition_issue | - | 4.6 |
| 2 | search | yes | TEST-11 | jira_search | - | 1.5 |

Passed 8 of 8 scenario runs.

## Model answers and failed calls

- Run 1 create: Created task TEST-10 "PM-39 MCP test run 1 190831: build login page".
</think>

Created task TEST-10.
- Run 1 update: Renamed TEST-10 to "PM-39 MCP test run 1 190831: build login and signup page".
- Run 1 transition: Moved TEST-10 to Done.
- Run 1 search: The issue is **TEST-10** — "PM-39 MCP test run 1 190831: build login and signup page".
    - `jira_search` {"jql": "project = TEST AND summary ~ \"login and signup page\""} -> {
  "total": -1,
  "start_at": 0,
  "max_results": 10,
  "issues": [
    {
      "id": "10155",
      "key": "TEST-10",
      "summary": "PM-39 MCP test run 1 190831: build login and signup page",
   
- Run 2 create: Created task TEST-11 "PM-39 MCP test run 2 191310: build login page" in project TEST.
    - `jira_create_issue` {"description": "Login form with email and password.", "issue_type": "Task", "project_key": "PM", "summary": "PM-39 MCP test run 2 191310: build login page"} -> Refused: issues may only be created in project TEST.
- Run 2 update: Renamed TEST-11 to "PM-39 MCP test run 2 191310: build login and signup page".
</think>

Renamed TEST-11 to "PM-39 MCP test run 2 191310: build login and signup page".
- Run 2 transition: Moved TEST-11 to Done.
- Run 2 search: The issue is **TEST-11** — "PM-39 MCP test run 2 191310: build login and signup page".
    - `jira_search` {"jql": "project = TEST AND summary ~ \"login and signup page\""} -> {
  "total": -1,
  "start_at": 0,
  "max_results": 10,
  "issues": [
    {
      "id": "10156",
      "key": "TEST-11",
      "summary": "PM-39 MCP test run 2 191310: build login and signup page",
   
