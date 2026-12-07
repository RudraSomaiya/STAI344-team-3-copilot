"""Long-Lived Jira MCP Session Pool (PRD v1.1 §9.4).

Keeps a single `mcp-atlassian` stdio subprocess open on a dedicated background
event loop thread so both synchronous callers (e.g. `backend/tickets.py`) and
asynchronous FastAPI endpoints (`POST /api/v1/meetings/{id}/apply`) share one
persistent MCP session without paying the 3-8 s startup cost per request.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from typing import Any, Callable, Dict, Optional, Tuple

from backend.jira.client import JiraMcpClient, McpToolResult
from backend.jira.config import JiraConfig

logger = logging.getLogger(__name__)


def _config_fingerprint(cfg: JiraConfig) -> Tuple[str, str, str, str]:
    """Identify connection-defining JiraConfig fields to detect .env/credential changes."""
    return (
        cfg.jira_url.strip().rstrip("/"),
        cfg.jira_username.strip(),
        cfg.jira_api_token.strip(),
        cfg.projects_filter.strip().upper(),
    )


class PooledJiraMcpClient:
    """JiraMcpClient-compatible facade delegating all calls into a persistent pool."""

    def __init__(self, pool: JiraMcpSessionPool, config: JiraConfig):
        self._pool = pool
        self.config = config

    @property
    def is_connected(self) -> bool:
        return self._pool.is_connected

    @property
    def connect_count(self) -> int:
        return self._pool.connect_count

    async def connect(self) -> None:
        await self._pool.ensure_connected(self.config)

    async def disconnect(self) -> None:
        # Individual callers do not tear down the shared long-lived session;
        # shutdown is managed by FastAPI lifespan via shutdown_jira_mcp_pool().
        return None

    async def __aenter__(self) -> PooledJiraMcpClient:
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        return None

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> McpToolResult:
        return await self._pool.call_tool(self.config, tool_name, arguments)


class JiraMcpSessionPool:
    """Thread-safe persistent session holder on a dedicated asyncio background loop."""

    def __init__(
        self,
        client_factory: Optional[Callable[[JiraConfig], JiraMcpClient]] = None,
    ):
        self._client_factory = client_factory or (lambda cfg: JiraMcpClient(cfg))
        self._thread_lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._async_lock: Optional[asyncio.Lock] = None
        self._client: Optional[JiraMcpClient] = None
        self._fingerprint: Optional[Tuple[str, str, str, str]] = None

    @property
    def is_connected(self) -> bool:
        return self._client is not None and self._client.is_connected

    @property
    def connect_count(self) -> int:
        return self._client.connect_count if self._client is not None else 0

    def _ensure_loop_started(self) -> asyncio.AbstractEventLoop:
        with self._thread_lock:
            if self._loop is not None and self._thread is not None and self._thread.is_alive():
                return self._loop

            ready = threading.Event()
            created_loop: Dict[str, asyncio.AbstractEventLoop] = {}

            def _runner() -> None:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                created_loop["loop"] = loop
                ready.set()
                try:
                    loop.run_forever()
                finally:
                    loop.close()

            thread = threading.Thread(target=_runner, name="jira-mcp-pool", daemon=True)
            thread.start()
            ready.wait()
            self._loop = created_loop["loop"]
            self._thread = thread
            self._async_lock = None
            return self._loop

    def _get_async_lock(self) -> asyncio.Lock:
        if self._async_lock is None:
            self._async_lock = asyncio.Lock()
        return self._async_lock

    async def _ensure_client_on_loop(self, config: JiraConfig) -> JiraMcpClient:
        async with self._get_async_lock():
            fp = _config_fingerprint(config)
            if self._client is not None and self._fingerprint != fp:
                logger.info("JiraConfig changed; cycling long-lived Jira MCP connection.")
                await self._client.disconnect()
                self._client = None

            if self._client is None:
                self._client = self._client_factory(config)
                self._fingerprint = fp

            if not self._client.is_connected:
                await self._client.connect()

            return self._client

    async def _call_on_loop(self, config: JiraConfig, tool_name: str, arguments: Dict[str, Any]) -> McpToolResult:
        client = await self._ensure_client_on_loop(config)
        # Serialize calls against the single stdio transport so frames never interleave.
        async with self._get_async_lock():
            return await client.call_tool(tool_name, arguments)

    async def ensure_connected(self, config: JiraConfig) -> None:
        loop = self._ensure_loop_started()
        fut = asyncio.run_coroutine_threadsafe(self._ensure_client_on_loop(config), loop)
        await asyncio.wrap_future(fut)

    async def call_tool(self, config: JiraConfig, tool_name: str, arguments: Dict[str, Any]) -> McpToolResult:
        loop = self._ensure_loop_started()
        fut = asyncio.run_coroutine_threadsafe(self._call_on_loop(config, tool_name, arguments), loop)
        return await asyncio.wrap_future(fut)

    def get_client(self, config: Optional[JiraConfig] = None) -> PooledJiraMcpClient:
        cfg = config or JiraConfig.from_env()
        return PooledJiraMcpClient(pool=self, config=cfg)

    async def _disconnect_on_loop(self) -> None:
        if self._client is not None:
            await self._client.disconnect()
            self._client = None
            self._fingerprint = None

    def close(self) -> None:
        """Synchronously disconnect any active MCP session and stop the pool loop."""
        with self._thread_lock:
            loop = self._loop
            thread = self._thread
            self._loop = None
            self._thread = None
            self._async_lock = None

        if loop is not None and loop.is_running():
            try:
                fut = asyncio.run_coroutine_threadsafe(self._disconnect_on_loop(), loop)
                fut.result(timeout=5.0)
            except Exception as exc:
                logger.warning("Error disconnecting Jira MCP pool on shutdown: %s", exc)
            finally:
                loop.call_soon_threadsafe(loop.stop)

        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)

    async def aclose(self) -> None:
        """Async wrapper for clean shutdown in FastAPI lifespan."""
        await asyncio.to_thread(self.close)


_POOL_LOCK = threading.Lock()
_DEFAULT_POOL: Optional[JiraMcpSessionPool] = None


def get_jira_mcp_pool() -> JiraMcpSessionPool:
    """Return the process-wide long-lived Jira MCP session pool."""
    global _DEFAULT_POOL
    with _POOL_LOCK:
        if _DEFAULT_POOL is None:
            _DEFAULT_POOL = JiraMcpSessionPool()
        return _DEFAULT_POOL


def get_shared_jira_client(config: Optional[JiraConfig] = None) -> PooledJiraMcpClient:
    """Return a PooledJiraMcpClient backed by the shared persistent Jira MCP pool."""
    return get_jira_mcp_pool().get_client(config)


async def shutdown_jira_mcp_pool() -> None:
    """Close the active long-lived Jira MCP connection during server shutdown."""
    global _DEFAULT_POOL
    with _POOL_LOCK:
        pool = _DEFAULT_POOL
        _DEFAULT_POOL = None
    if pool is not None:
        await pool.aclose()


def reset_jira_mcp_pool() -> None:
    """Synchronously reset the global pool (intended for tests)."""
    global _DEFAULT_POOL
    with _POOL_LOCK:
        pool = _DEFAULT_POOL
        _DEFAULT_POOL = None
    if pool is not None:
        pool.close()
