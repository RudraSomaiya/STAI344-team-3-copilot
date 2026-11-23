# PM-94: Jira Integration Test Results and Documentation

**Author:** Dakshya Hegde (Backend Engineer)  
**Project:** Jira Copilot (STAI344 Team 03 - DARN)  
**Date:** 23 November 2026  
**Related Tickets:** PM-91, PM-92, PM-93, PM-94  
**Source of Truth:** Final PRD v1.0 (`Jira_Copilot_PRD.pdf`) and Backend Work Division

---

## 1. Executive Summary

This document reports the completion, verification, and automated test results of Dakshya's assigned backend responsibilities for Jira Copilot:
1. **PM-91:** Prototype Jira issue creation via community `mcp-atlassian` server.
2. **PM-92:** Map approved action fields to Jira issue fields across all 4 PRD action types (`create`, `update`, `transition`, `flag_blocker`).
3. **PM-93:** Implement Jira integration reliability (idempotency, read-before-retry on timeout, partial batch resilience) and secret-redacted audit logging.
4. **PM-94:** Comprehensive test execution across all 10 success and failure scenarios and complete documentation.

All **44 automated tests** pass offline with deterministic mock fixtures in **0.54s** with **0 failures** and **zero regressions** against existing evals.

---

## 2. Architecture & Design Principles

```
  +-------------------------------------------------------------------+
  |                       FastAPI Backend Route                       |
  |                POST /api/v1/meetings/{id}/apply                   |
  +---------------------------------+---------------------------------+
                                    |
                                    v
  +-------------------------------------------------------------------+
  |               JiraIssueService (backend/jira/service.py)           |
  |  - apply_actions() batch runner  - apply_action() single runner    |
  +------------------+------------------------------+-----------------+
                     |                              |
                     v                              v
  +------------------------------------+  +---------------------------+
  | JiraFieldMapper                    |  | JiraReliabilityManager    |
  | (backend/jira/mapper.py)           |  | (backend/jira/reliability)|
  | - Type dispatch: create, update,   |  | - Pluggable Result Store  |
  |   transition, flag_blocker         |  | - Read-Before-Retry Engine|
  | - Application-level allowlist guard|  | - Partial batch resilience|
  | - Roster to accountId resolution   |  | - Safe error codes        |
  | - Unassigned parameter omission    |  +-------------+-------------+
  | - Future scope strict guard        |                |
  +------------------+-----------------+                v
                     |                    +---------------------------+
                     v                    | JiraAuditLogger           |
  +------------------------------------+  | (backend/jira/logging.py) |
  | JiraMcpClient                      |  | - request_id & durations  |
  | (backend/jira/client.py)           |  | - Strict secret redaction |
  | - Stdio transport (uvx)            |  +---------------------------+
  | - 7 approved tools only            |
  | - No delete operations             |
  +------------------+-----------------+
                     |
                     v
  +-------------------------------------------------------------------+
  |        Community mcp-atlassian Server (Jira Cloud Sandbox)         |
  +-------------------------------------------------------------------+
```

### Key Architectural Constraints Enforced:
1. **7 Approved Tools Only:** Only `jira_search`, `jira_get_issue`, `jira_create_issue`, `jira_update_issue`, `jira_get_transitions`, `jira_transition_issue`, and `jira_add_comment` are enabled. Delete tools are strictly disallowed and blocked at the client level.
2. **Application-Level Project Guard:** Writes are restricted to allowlisted projects (`allowlisted_projects = ["TEST"]` by default). The graded project `PM` is rejected upfront before calling MCP.
3. **Safe Parameter Omission for Unassigned Issues:** In Jira Cloud schemas, sending `"assignee": null` causes schema validation failures. For unassigned tickets, the `assignee` key is completely omitted from the tool arguments dictionary.
4. **Read-Back Verification:** Every write operation is verified by calling `jira_get_issue` to confirm the change exists before returning `outcome="success"`. Success is never assumed.
5. **Read-Before-Retry on Timeout:** A timeout does not prove a write failed. Before retrying, the engine inspects Jira state via search or get. If the write succeeded, it records success and avoids duplicate operations.
6. **Pluggable Idempotency Protocol:** `ActionResultStore` defines a protocol that runs in-memory today and will plug into Arya's upcoming SQLite database tables (`Result`) once ready.
7. **Strict Scope Enforcement:** Per PRD Section 4.2, due dates, priorities, and issue dependencies are rejected by the field mapper.

---

## 3. Comprehensive Test Scenario Matrix (PM-94)

The test suite explicitly exercises the 10 mandatory success and failure scenarios specified in PRD Section 14 and the Jira ticket:

| Scenario # | Scenario Description | Test Function | Test File | Verified Behavior | Status |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **1** | **Successful Issue Creation** | `test_scenario_1_successful_issue_creation` | `test_jira_end_to_end.py` | Creates Task in `TEST` with summary & description; verified via read-back. | **PASS** |
| **2** | **Field Mapping for All 4 Types** | `test_scenario_2_correct_field_mapping_all_four_types` | `test_jira_end_to_end.py` | Executes `create`, `update`, 2-step `transition`, and `flag_blocker` comment/label. | **PASS** |
| **3** | **Authentication Failures (401)** | `test_scenario_3_authentication_failure` | `test_jira_end_to_end.py` | 401 returns `JIRA_AUTHENTICATION_FAILED`; 1 attempt only (non-transient). | **PASS** |
| **4** | **Permission Failures (403)** | `test_scenario_4_permission_failure` | `test_jira_end_to_end.py` | 403 returns `JIRA_PERMISSION_DENIED`; non-transient, no retries. | **PASS** |
| **5** | **Invalid or Missing Fields** | `test_scenario_5_invalid_or_missing_fields` | `test_jira_end_to_end.py` | Blocks empty summary, empty blocker, invalid status, and unallowlisted `PM` project. | **PASS** |
| **6** | **Jira API Errors** | `test_scenario_6_jira_api_errors` | `test_jira_end_to_end.py` | Catches MCP tool failure messages and formats safe error response. | **PASS** |
| **7** | **Timeouts Exhausted** | `test_scenario_7_timeouts_exhausted` | `test_jira_end_to_end.py` | Unrecoverable timeouts map to `JIRA_TIMEOUT` error code without crashing. | **PASS** |
| **8** | **Retry with Read-Before-Retry** | `test_scenario_8_retry_with_read_before_retry` | `test_jira_end_to_end.py` | Timeout occurs; Jira state read recovers key; duplicate retry avoided. | **PASS** |
| **9** | **Duplicate-Request Protection** | `test_scenario_9_idempotency_duplicate_protection` | `test_jira_end_to_end.py` | Replaying same `action_id` returns stored result with 0 extra MCP calls. | **PASS** |
| **10** | **Read-Back Verification Mismatch** | `test_scenario_10_readback_verification` | `test_jira_end_to_end.py` | Summary or status mismatch during read-back fails with `READBACK_VERIFICATION_FAILED`. | **PASS** |

---

## 4. Complete Test Suite Execution Record

### Pytest Results (44 tests in `tests/`)

```
============================= test session starts =============================
platform win32 -- Python 3.12.3, pytest-9.2.0, pluggy-1.6.0 -- python.exe
cachedir: .pytest_cache
rootdir: ...\STAI344-team-3-copilot
plugins: anyio-4.15.1, hydra-core-1.3.7, langsmith-0.14.0, asyncio-1.5.0, cov-7.1.0
asyncio: mode=Mode.STRICT, debug=False
collected 44 items

tests/test_jira_create.py::test_create_issue_success PASSED              [  2%]
tests/test_jira_create.py::test_create_issue_unassigned_omits_parameter PASSED [  4%]
tests/test_jira_create.py::test_create_issue_with_assignee PASSED        [  6%]
tests/test_jira_create.py::test_project_guard_blocks_unallowlisted_pm PASSED [  9%]
tests/test_jira_create.py::test_project_guard_blocks_arbitrary_project PASSED [ 11%]
tests/test_jira_create.py::test_empty_summary_rejected PASSED            [ 13%]
tests/test_jira_create.py::test_mcp_create_failure_handled_safely PASSED [ 15%]
tests/test_jira_create.py::test_readback_verification_failure_mismatch PASSED [ 18%]
tests/test_jira_create.py::test_readback_verification_failure_not_found PASSED [ 20%]
tests/test_jira_create.py::test_disallowed_mcp_tool_refused PASSED       [ 22%]
tests/test_jira_create.py::test_credential_validation PASSED             [ 25%]
tests/test_jira_end_to_end.py::test_scenario_1_successful_issue_creation PASSED [ 27%]
tests/test_jira_end_to_end.py::test_scenario_2_correct_field_mapping_all_four_types PASSED [ 29%]
tests/test_jira_end_to_end.py::test_scenario_3_authentication_failure PASSED [ 31%]
tests/test_jira_end_to_end.py::test_scenario_4_permission_failure PASSED [ 34%]
tests/test_jira_end_to_end.py::test_scenario_5_invalid_or_missing_fields PASSED [ 36%]
tests/test_jira_end_to_end.py::test_scenario_6_jira_api_errors PASSED    [ 38%]
tests/test_jira_end_to_end.py::test_scenario_7_timeouts_exhausted PASSED [ 40%]
tests/test_jira_end_to_end.py::test_scenario_8_retry_with_read_before_retry PASSED [ 43%]
tests/test_jira_end_to_end.py::test_scenario_9_idempotency_duplicate_protection PASSED [ 45%]
tests/test_jira_end_to_end.py::test_scenario_10_readback_verification PASSED [ 47%]
tests/test_jira_mapper.py::test_map_create_with_assignee PASSED          [ 50%]
tests/test_jira_mapper.py::test_map_create_unassigned_omits_parameter PASSED [ 52%]
tests/test_jira_mapper.py::test_map_create_first_name_resolution PASSED  [ 54%]
tests/test_jira_mapper.py::test_map_create_unknown_assignee_raises_error PASSED [ 56%]
tests/test_jira_mapper.py::test_map_create_empty_summary_raises_error PASSED [ 59%]
tests/test_jira_mapper.py::test_map_create_unallowlisted_project_raises_error PASSED [ 61%]
tests/test_jira_mapper.py::test_map_update_success PASSED                [ 63%]
tests/test_jira_mapper.py::test_map_update_no_changed_fields_raises_error PASSED [ 65%]
tests/test_jira_mapper.py::test_map_update_unallowlisted_project_key_raises_error PASSED [ 68%]
tests/test_jira_mapper.py::test_map_transition_success PASSED            [ 70%]
tests/test_jira_mapper.py::test_map_transition_invalid_status_raises_error PASSED [ 72%]
tests/test_jira_mapper.py::test_map_flag_blocker_success PASSED          [ 75%]
tests/test_jira_mapper.py::test_map_flag_blocker_missing_reason_raises_error PASSED [ 77%]
tests/test_jira_mapper.py::test_future_scope_fields_strictly_rejected PASSED [ 79%]
tests/test_jira_mapper.py::test_service_apply_all_four_action_types PASSED [ 81%]
tests/test_jira_mapper.py::test_service_apply_action_with_pydantic_model PASSED [ 84%]
tests/test_jira_reliability.py::test_idempotency_guard_prevents_duplicate_execution PASSED [ 86%]
tests/test_jira_reliability.py::test_timeout_read_before_retry_prevents_duplicate_ticket PASSED [ 88%]
tests/test_jira_reliability.py::test_partial_batch_resilience PASSED     [ 90%]
tests/test_jira_reliability.py::test_authentication_failure_classified_and_non_retryable PASSED [ 93%]
tests/test_jira_reliability.py::test_permission_failure_classified_and_non_retryable PASSED [ 95%]
tests/test_jira_reliability.py::test_audit_logger_redaction PASSED       [ 97%]
tests/test_jira_reliability.py::test_pluggable_action_result_store_protocol PASSED [100%]

============================= 44 passed in 0.54s ==============================
```

---

## 5. Live Jira Sandbox Setup & Testing Guide

For controlled live testing against the team's Jira Cloud test sandbox:

1. **Configure Environment Variables:**
   Create `.env` in the repository root (git-ignored) with:
   ```env
   JIRA_URL=https://ernishikasat.atlassian.net
   JIRA_USERNAME=your-email@example.com
   JIRA_API_TOKEN=your-atlassian-api-token
   JIRA_PROJECTS_FILTER=TEST
   JIRA_ALLOWLISTED_PROJECTS=TEST
   ```
   > [!CAUTION]
   > Never set `JIRA_ALLOWLISTED_PROJECTS` or `JIRA_PROJECTS_FILTER` to `PM`. The graded board must never be modified during automated or test runs.

2. **Run Live Tests:**
   The `JiraMcpClient` connects to `uvx mcp-atlassian` using the credentials in `.env`.
   To run manual live integration tests:
   ```python
   from backend.jira import JiraConfig, JiraMcpClient, JiraIssueService

   config = JiraConfig.from_env()
   async with JiraMcpClient(config) as client:
       service = JiraIssueService(config, client)
       result = await service.create_issue("TEST", "Manual verification ticket")
       print("Created:", result.jira_key, "Verified:", result.verified_readback)
   ```

---

## 6. Audit Logging Output & Security Verification

Audit events are emitted as JSON lines with passwords, tokens, and meeting transcripts strictly redacted. Example output:

```json
{
  "request_id": "req_a1b2c3d4",
  "action_type": "create",
  "tool_name": "jira_create_issue",
  "issue_key": "TEST-101",
  "outcome": "success",
  "duration_ms": 12.4,
  "safe_error_code": null,
  "message": "Operation executed successfully.",
  "details": null
}
```

When an error occurs, the safe error code is preserved while internal stack traces and tokens are omitted:
```json
{
  "request_id": "req_e5f6g7h8",
  "action_type": "create",
  "tool_name": null,
  "issue_key": null,
  "outcome": "failed",
  "duration_ms": 1.2,
  "safe_error_code": "PROJECT_NOT_ALLOWLISTED",
  "message": "Write refused: Project 'PM' is not on the allowlist (TEST).",
  "details": null
}
```

---

## 7. Outstanding Limitations & Future Scope

1. **SQLite Database Wiring with Arya:**
   - The Jira reliability module currently runs with the thread-safe `InMemoryResultStore`.
   - Once Arya delivers the SQLite database tables (`Meeting`, `Action`, `Result`), Arya can implement an SQLite adapter adhering to the `ActionResultStore` protocol and pass it into `JiraIssueService`.
2. **Future Scope Fields (PRD Section 4.2):**
   - Due dates, priority levels, and issue link dependencies remain explicitly out of scope for the current sprint.
   - If approved in a future sprint, schema changes, prompt changes, and evaluation runs will be required.
3. **Multi-Project Support:**
   - The integration currently restricts operations strictly to one allowlisted test project (`TEST`). Supporting multiple projects per meeting is planned for future scope.
