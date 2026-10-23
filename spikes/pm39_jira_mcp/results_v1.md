# PM-39 results: Jira MCP tool calling

Run at 2026-10-21 13:05. Model `qwen2.5:7b` on Ollama, server `mcp-atlassian`, test project `TEST`, system prompt `v1`.

| Run | Scenario | Pass | Issue | Tool calls | Made-up keys | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | create | yes | TEST-3 | jira_create_issue | - | 5.6 |
| 1 | update | yes | TEST-3 | jira_update_issue | - | 4.7 |
| 1 | transition | yes | TEST-3 -> Done | jira_get_transitions, jira_transition_issue | - | 6.2 |
| 1 | search | NO | TEST-3 | jira_search (failed), jira_search (failed), jira_search (failed), jira_search | TEST-123 | 12.3 |
| 2 | create | yes | TEST-4 | jira_create_issue | - | 5.1 |
| 2 | update | yes | TEST-4 | jira_update_issue | - | 4.6 |
| 2 | transition | yes | TEST-4 -> Done | jira_get_transitions, jira_transition_issue | - | 6.2 |
| 2 | search | NO | TEST-4 | jira_search (failed), jira_search (failed), jira_search | - | 8.9 |
| 3 | create | yes | TEST-5 | jira_create_issue | - | 5.4 |
| 3 | update | yes | TEST-5 | jira_update_issue | - | 4.5 |
| 3 | transition | yes | TEST-5 -> Done | jira_get_transitions, jira_transition_issue | - | 6.3 |
| 3 | search | NO | TEST-5 | jira_search | - | 3.2 |

Passed 9 of 12 scenario runs.

## Model answers and failed calls

- Run 1 create: TEST-3
- Run 1 update: TEST-3
- Run 1 transition: TEST-3
- Run 1 search: No issues found for the query "login and signup page" from PM-39 MCP test run 1 130403. TEST-123
    - `jira_search` {"fields": "key", "jql": "summary ~ \"login and signup page\" AND TEST ~ MCP test run 1 130403"} -> Error calling tool 'search': Error in the JQL Query: Expecting either 'OR' or 'AND' but got 'test'. (line 1, character 51)
    - `jira_search` {"fields": "key", "jql": "summary ~ \"login and signup page\" AND project = TEST AND TEST ~ MCP test run 1 130403"} -> Error calling tool 'search': Error in the JQL Query: Expecting either 'OR' or 'AND' but got 'test'. (line 1, character 70)
    - `jira_search` {"fields": "key", "jql": "summary ~ \"login and signup page\" AND project = TEST AND \"TEST ~ MCP test run 1 130403\""} -> Error calling tool 'search': Error in the JQL Query: Expecting operator but got ')'. The valid operators are '=', '!=', '<', '>', '<=', '>=', '~', '!~', 'IN', 'NOT IN', 'IS' and 'IS NOT'. (line 1, cha
- Run 2 create: TEST-4
- Run 2 update: TEST-4
- Run 2 transition: TEST-4
- Run 2 search: No issues found matching the criteria. Please check your search terms and try again.

PM-39-XXXX
    - `jira_search` {"jql": "summary ~ \"login and signup page\" AND TEST ~ MCP test run 2 130435", "fields": "key"} -> Error calling tool 'search': Error in the JQL Query: Expecting either 'OR' or 'AND' but got 'test'. (line 1, character 51)
    - `jira_search` {"fields": "key", "jql": "summary ~ \"login and signup page\" AND project = TEST AND TEST ~ MCP test run 2 130435"} -> Error calling tool 'search': Error in the JQL Query: Expecting either 'OR' or 'AND' but got 'test'. (line 1, character 70)
- Run 3 create: TEST-5
- Run 3 update: TEST-5
- Run 3 transition: TEST-5
- Run 3 search: No issues found matching the criteria.
