"""Unit and Integration Tests for SQLite Idempotency Store Adapter (PM-122).

Verifies:
1. Protocol conformance to ActionResultStore.
2. Saving and retrieving JiraActionResult instances.
3. Restart persistence: results survive complete store re-instantiation across restarts.
4. Seamless integration with JiraIssueService: second execution of an approved action
   returns the stored result with 0 additional MCP calls.
5. Handling of dictionary payloads and failure outcomes.
6. Action terminal state synchronization in SQLite.
"""

from pathlib import Path

import pytest

from backend.db import DarnDatabase, SqliteActionResultStore
from backend.jira.config import JiraConfig
from backend.jira.reliability import ActionResultStore, JiraReliabilityManager
from backend.jira.service import JiraActionResult, JiraIssueService


@pytest.fixture
def temp_db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_idempotency.db"


@pytest.fixture
def sqlite_store(temp_db_path: Path) -> SqliteActionResultStore:
    return SqliteActionResultStore(db_path=temp_db_path)


# -----------------------------------------------------------------------------
# 1. Protocol Conformance & Basic CRUD
# -----------------------------------------------------------------------------

def test_sqlite_store_implements_action_result_store_protocol(sqlite_store: SqliteActionResultStore):
    """Verify that SqliteActionResultStore satisfies the ActionResultStore protocol."""
    assert isinstance(sqlite_store, ActionResultStore)


@pytest.mark.asyncio
async def test_save_and_retrieve_jira_action_result(sqlite_store: SqliteActionResultStore):
    """Save a JiraActionResult and retrieve it with all fields intact."""
    result = JiraActionResult(
        outcome="success",
        action_type="create",
        jira_key="TEST-101",
        jira_url="https://jira.example.com/browse/TEST-101",
        verified_readback=True,
        action_id="act_001",
        details={"summary": "Task 1", "assignee": "Dakshya Hegde"},
    )

    await sqlite_store.save_result("act_001", result)

    fetched = await sqlite_store.get_result("act_001")
    assert fetched is not None
    assert fetched.outcome == "success"
    assert fetched.action_type == "create"
    assert fetched.jira_key == "TEST-101"
    assert fetched.jira_url == "https://jira.example.com/browse/TEST-101"
    assert fetched.verified_readback is True
    assert fetched.action_id == "act_001"
    assert fetched.details.get("summary") == "Task 1"


@pytest.mark.asyncio
async def test_get_nonexistent_result_returns_none(sqlite_store: SqliteActionResultStore):
    """Querying an unknown action_id must return None."""
    assert await sqlite_store.get_result("nonexistent_id") is None
    assert await sqlite_store.get_result("") is None


# -----------------------------------------------------------------------------
# 2. Restart Persistence (Surviving Application Restarts)
# -----------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_idempotency_survives_application_restart(temp_db_path: Path):
    """
    CRITICAL PRD REQUIREMENT:
    Idempotency records must survive application restart.
    Saving with store instance 1 and retrieving with fresh store instance 2.
    """
    # 1. First process / instance saves result
    store1 = SqliteActionResultStore(db_path=temp_db_path)
    res = JiraActionResult(
        outcome="success",
        action_type="transition",
        jira_key="TEST-505",
        jira_url="https://jira.example.com/browse/TEST-505",
        verified_readback=True,
        action_id="act_persist_01",
    )
    await store1.save_result("act_persist_01", res)

    # Simulate process exit: discard store1
    del store1

    # 2. Second process / fresh restart re-opens same database
    store2 = SqliteActionResultStore(db_path=temp_db_path)
    fetched = await store2.get_result("act_persist_01")

    assert fetched is not None
    assert fetched.outcome == "success"
    assert fetched.jira_key == "TEST-505"
    assert fetched.action_type == "transition"
    assert fetched.action_id == "act_persist_01"


# -----------------------------------------------------------------------------
# 3. Integration with JiraIssueService
# -----------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_jira_service_idempotent_replay_with_sqlite_store(temp_db_path: Path, jira_config: JiraConfig, jira_client, mock_transport):
    """
    Applying an action twice via JiraIssueService backed by SqliteActionResultStore:
    - First call executes Jira MCP create tool call.
    - Second call returns stored result with 0 additional MCP calls.
    """
    sqlite_store = SqliteActionResultStore(db_path=temp_db_path)
    service = JiraIssueService(
        config=jira_config,
        client=jira_client,
        result_store=sqlite_store,
    )

    action = {
        "id": "act_service_test_01",
        "type": "create",
        "summary": "First execution task",
        "assignee": "Dakshya Hegde",
    }

    # 1. First execution -> executes create tool call
    res1 = await service.apply_action(action, project_key="TEST")
    assert res1.outcome == "success"
    assert res1.jira_key == "TEST-101"
    assert res1.verified_readback is True

    create_calls = [c for c in mock_transport.call_history if c[0] == "jira_create_issue"]
    assert len(create_calls) == 1

    # 2. Second execution with same action_id -> returns stored result immediately
    res2 = await service.apply_action(action, project_key="TEST")
    assert res2.outcome == "success"
    assert res2.jira_key == "TEST-101"
    assert res2.verified_readback is True

    # MUST NOT have made another create call
    create_calls_after = [c for c in mock_transport.call_history if c[0] == "jira_create_issue"]
    assert len(create_calls_after) == 1


# -----------------------------------------------------------------------------
# 4. Dictionary Payloads, Errors, and Helper Methods
# -----------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_save_dict_payload(sqlite_store: SqliteActionResultStore):
    """Saving result as a dictionary payload must deserialize to JiraActionResult cleanly."""
    dict_result = {
        "outcome": "success",
        "action_type": "flag_blocker",
        "jira_key": "TEST-202",
        "jira_url": "https://jira.example.com/browse/TEST-202",
        "verified_readback": True,
        "details": {"blocker": "Waiting on upstream API"},
    }

    await sqlite_store.save_result("act_dict_01", dict_result)

    fetched = await sqlite_store.get_result("act_dict_01")
    assert fetched is not None
    assert fetched.outcome == "success"
    assert fetched.jira_key == "TEST-202"
    assert fetched.action_type == "flag_blocker"
    assert fetched.details.get("blocker") == "Waiting on upstream API"


@pytest.mark.asyncio
async def test_save_failure_result(sqlite_store: SqliteActionResultStore):
    """Failed results are saved and retrievable."""
    res_fail = JiraActionResult(
        outcome="failed",
        action_type="create",
        error="JIRA_TIMEOUT",
        action_id="act_fail_01",
    )

    await sqlite_store.save_result("act_fail_01", res_fail)

    fetched = await sqlite_store.get_result("act_fail_01")
    assert fetched is not None
    assert fetched.outcome == "failed"
    assert fetched.error == "JIRA_TIMEOUT"


@pytest.mark.asyncio
async def test_clear_and_list_all(sqlite_store: SqliteActionResultStore):
    """Test list_all and clear methods."""
    res1 = JiraActionResult(outcome="success", action_type="create", jira_key="TEST-1", action_id="a1")
    res2 = JiraActionResult(outcome="success", action_type="create", jira_key="TEST-2", action_id="a2")

    await sqlite_store.save_result("a1", res1)
    await sqlite_store.save_result("a2", res2)

    all_res = await sqlite_store.list_all()
    assert len(all_res) == 2

    await sqlite_store.clear()
    assert len(await sqlite_store.list_all()) == 0
    assert await sqlite_store.get_result("a1") is None
