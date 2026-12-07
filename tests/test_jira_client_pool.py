"""Unit and Lifecycle Tests for Long-Lived Jira MCP Session Pool (PM-136 / PRD v1.1 §9.4).

Verifies:
1. One persistent MCP session is shared across sync snapshots (backend/tickets.py) and
   async apply runs (JiraIssueService) without reconnecting per request.
2. Concurrent calls only connect once (async & thread locking).
3. Broken-pipe / closed-stream recovery auto-reconnects on read-only tools and
   resets safely without blind retry on write tools.
4. Credential/config fingerprint changes cleanly cycle the pooled session.
5. FastAPI lifespan cleanly disconnects and shuts down the persistent pool.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import json
from typing import Any, Dict

import pytest
from fastapi.testclient import TestClient
from mcp.types import CallToolResult, TextContent

from backend import tickets
from backend.jira import pool as pool_mod
from backend.jira.client import JiraMcpClient
from backend.jira.config import JiraConfig
from backend.jira.pool import (
    JiraMcpSessionPool,
    get_shared_jira_client,
    reset_jira_mcp_pool,
    shutdown_jira_mcp_pool,
)
from backend.jira.service import JiraIssueService
from backend.main import app
from backend.services import jira_gateway
from tests.api_helpers import fresh_db  # noqa: F401
from tests.conftest import MockMcpTransport


@pytest.fixture(autouse=True)
def clean_global_pool():
    reset_jira_mcp_pool()
    jira_gateway._build_service.cache_clear()
    yield
    reset_jira_mcp_pool()
    jira_gateway._build_service.cache_clear()


@pytest.mark.asyncio
async def test_concurrent_connect_only_opens_once(jira_config: JiraConfig):
    """Multiple concurrent call_tool() invocations on a fresh JiraMcpClient connect only once."""
    created_transports = []

    def factory():
        t = MockMcpTransport()
        t.issues["TEST-1"] = {
            "key": "TEST-1",
            "summary": "Concurrent read",
            "status": {"name": "To Do"},
            "labels": [],
        }
        created_transports.append(t)
        return t

    client = JiraMcpClient(config=jira_config, transport_factory=factory)
    results = await asyncio.gather(
        *[client.call_tool("jira_get_issue", {"issue_key": "TEST-1"}) for _ in range(8)]
    )
    assert all(r.success for r in results)
    assert client.connect_count == 1
    assert len(created_transports) == 1


@pytest.mark.asyncio
async def test_broken_pipe_auto_reconnects_on_read_only_tool(jira_config: JiraConfig):
    """Read-only tools (jira_search, jira_get_issue) recover automatically from a broken pipe."""
    attempts = 0
    healthy_transport = MockMcpTransport()
    healthy_transport.issues["TEST-10"] = {
        "key": "TEST-10",
        "summary": "Active ticket",
        "status": {"name": "To Do"},
        "labels": [],
    }

    class BrokenPipeTransport:
        async def call_tool(self, name: str, arguments: Dict[str, Any]):
            raise BrokenPipeError("mcp-atlassian stdio pipe closed")

    def factory():
        nonlocal attempts
        attempts += 1
        return BrokenPipeTransport() if attempts == 1 else healthy_transport

    client = JiraMcpClient(config=jira_config, transport_factory=factory)
    res = await client.call_tool("jira_search", {"jql": "project = 'TEST'"})

    assert res.success is True
    assert client.connect_count == 2
    assert res.data["issues"][0]["key"] == "TEST-10"


@pytest.mark.asyncio
async def test_broken_pipe_on_write_resets_session_without_blind_retry(jira_config: JiraConfig):
    """Write tools reset the dead connection on pipe failure without blindly double-calling Jira."""
    write_attempts = 0

    class BrokenWriteTransport:
        async def call_tool(self, name: str, arguments: Dict[str, Any]):
            nonlocal write_attempts
            write_attempts += 1
            raise BrokenPipeError("pipe died mid-write")

    client = JiraMcpClient(config=jira_config, transport_factory=BrokenWriteTransport)
    res = await client.call_tool(
        "jira_create_issue",
        {"project_key": "TEST", "summary": "Write once", "issue_type": "Task"},
    )

    assert res.success is False
    assert "pipe died" in (res.error_message or "")
    assert write_attempts == 1
    assert client.is_connected is False  # next call will establish a clean connection


def test_shared_pool_reused_across_sync_tickets_and_async_apply(fresh_db, monkeypatch, jira_config: JiraConfig):
    """One persistent MCP connection serves both sync tickets.get_open_tickets() and async apply."""
    transport = MockMcpTransport()
    transport.issues["TEST-1"] = {
        "key": "TEST-1",
        "summary": "Shared session task",
        "status": {"name": "To Do", "statusCategory": {"key": "new", "name": "To Do"}},
        "issuetype": {"name": "Task"},
        "assignee": None,
        "labels": [],
        "comments": [],
    }
    created_clients = []

    def client_factory(cfg: JiraConfig) -> JiraMcpClient:
        c = JiraMcpClient(config=cfg, transport_factory=lambda: transport)
        created_clients.append(c)
        return c

    pool = JiraMcpSessionPool(client_factory=client_factory)
    monkeypatch.setattr(pool_mod, "_DEFAULT_POOL", pool)
    monkeypatch.setattr(tickets.JiraConfig, "from_env", classmethod(lambda cls, env_path=None: jira_config))
    monkeypatch.setattr(jira_gateway.JiraConfig, "from_env", classmethod(lambda cls, env_path=None: jira_config))
    monkeypatch.setenv("JIRA_MODE", "real")

    # 1. Two synchronous snapshot reads from worker threads / asyncio.run
    found_1 = tickets.get_open_tickets("TEST")
    found_2 = tickets.get_open_tickets("TEST")
    assert len(found_1) == 1 and len(found_2) == 1

    # 2. Async apply call via JiraIssueService sharing the same pool
    service = jira_gateway.get_jira_service()
    apply_res = asyncio.run(
        service.apply_action(
            {"id": "act_pool_1", "type": "transition", "issue_key": "TEST-1", "target_status": "In Progress"},
            project_key="TEST",
        )
    )
    assert apply_res.outcome == "success"
    assert apply_res.verified_readback is True

    # Strictly ONE underlying JiraMcpClient and ONE connect() call across all operations
    assert len(created_clients) == 1
    assert created_clients[0].connect_count == 1
    assert pool.is_connected is True

    # 3. Concurrent sync snapshots share the single connected transport safely
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        batch = list(executor.map(lambda _: tickets.get_open_tickets("TEST"), range(4)))
    assert all(len(items) == 1 for items in batch)
    assert created_clients[0].connect_count == 1


def test_pool_cycles_connection_when_config_changes(jira_config: JiraConfig):
    """Changing JiraConfig credentials cycles the pool cleanly to a new session."""
    transport = MockMcpTransport()
    pool = JiraMcpSessionPool(client_factory=lambda cfg: JiraMcpClient(config=cfg, transport_factory=lambda: transport))
    try:
        c1 = pool.get_client(jira_config)
        asyncio.run(c1.call_tool("jira_search", {"jql": "project = 'TEST'"}))
        assert pool.connect_count == 1

        new_cfg = JiraConfig(
            jira_url="https://other-instance.atlassian.net",
            jira_username=jira_config.jira_username,
            jira_api_token="different-token",
            projects_filter="TEST",
            allowlisted_projects=["TEST"],
        )
        c2 = pool.get_client(new_cfg)
        asyncio.run(c2.call_tool("jira_search", {"jql": "project = 'TEST'"}))
        # New client instance created and connected once for the updated credentials
        assert pool.connect_count == 1
        assert pool._client.config.jira_api_token == "different-token"
    finally:
        pool.close()


def test_fastapi_lifespan_closes_pool_on_shutdown(monkeypatch, jira_config: JiraConfig):
    """Exiting FastAPI lifespan cleanly disconnects and disposes the persistent Jira MCP pool."""
    transport = MockMcpTransport()
    disconnected = False

    class TrackedClient(JiraMcpClient):
        async def disconnect(self) -> None:
            nonlocal disconnected
            disconnected = True
            await super().disconnect()

    pool = JiraMcpSessionPool(
        client_factory=lambda cfg: TrackedClient(config=cfg, transport_factory=lambda: transport)
    )
    monkeypatch.setattr(pool_mod, "_DEFAULT_POOL", pool)

    with TestClient(app) as test_client:
        # Warm the pool while app is running
        client = get_shared_jira_client(jira_config)
        asyncio.run(client.call_tool("jira_search", {"jql": "project = 'TEST'"}))
        assert pool.is_connected is True
        assert test_client.get("/health").status_code == 200

    # Leaving TestClient triggers FastAPI lifespan shutdown -> shutdown_jira_mcp_pool()
    assert disconnected is True
    assert pool_mod._DEFAULT_POOL is None
