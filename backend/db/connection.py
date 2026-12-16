"""SQLite Database Connection Management & Initialization.

Provides thread-safe connection pooling, WAL mode, foreign key enforcement,
and automatic table initialization.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Optional, Union

from backend.db.schema import (
    CREATE_INDEXES,
    MEETINGS_MIGRATION_COLUMNS,
    TABLE_SCHEMA_STATEMENTS,
)

# Default database file in project root data/ directory
DEFAULT_DB_DIR = Path(__file__).resolve().parent.parent.parent / "data"
DEFAULT_DB_PATH = DEFAULT_DB_DIR / "darn.db"


def get_configured_db_path(custom_path: Optional[Union[str, Path]] = None) -> Union[str, Path]:
    """Resolve the active database path from arguments, environment, or default."""
    if custom_path is not None:
        return custom_path

    env_path = os.getenv("DARN_DB_PATH")
    if env_path:
        return Path(env_path)

    return DEFAULT_DB_PATH


def create_connection(db_path: Optional[Union[str, Path]] = None) -> sqlite3.Connection:
    """
    Create a new configured SQLite connection.

    Enforces:
    - row_factory = sqlite3.Row for dict-like column access
    - PRAGMA foreign_keys = ON for cascade delete integrity
    - PRAGMA busy_timeout = 5000ms for concurrent write resilience
    - PRAGMA journal_mode = WAL for concurrent reads and writes (disk-based only)
    """
    target_path = get_configured_db_path(db_path)

    is_memory = str(target_path) == ":memory:" or str(target_path).startswith("file::memory:")

    if not is_memory:
        p = Path(target_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(p), check_same_thread=False, timeout=10.0)
    else:
        conn = sqlite3.connect(":memory:", check_same_thread=False, timeout=10.0)

    conn.row_factory = sqlite3.Row

    # Performance and integrity pragmas
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")

    if not is_memory:
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
        except sqlite3.DatabaseError:
            pass

    return conn


@contextmanager
def get_db_connection(db_path: Optional[Union[str, Path]] = None) -> Generator[sqlite3.Connection, None, None]:
    """
    Context manager providing a transactional database connection.
    Automatically commits on normal exit and rolls back on unhandled exceptions.
    """
    conn = create_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _migrate_meetings_columns(conn: sqlite3.Connection) -> None:
    """Safely add PRD v1.1 columns to pre-existing v1.0 meetings tables."""
    existing_cols = {row["name"] for row in conn.execute("PRAGMA table_info(meetings)").fetchall()}
    for col_name, col_def in MEETINGS_MIGRATION_COLUMNS:
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE meetings ADD COLUMN {col_name} {col_def};")


def _migrate_teams_posts_columns(conn: sqlite3.Connection) -> None:
    """Safely add PRD v1.2 status column to pre-existing teams_posts tables."""
    from backend.db.schema import TEAMS_POSTS_MIGRATION_COLUMNS

    existing_cols = {row["name"] for row in conn.execute("PRAGMA table_info(teams_posts)").fetchall()}
    for col_name, col_def in TEAMS_POSTS_MIGRATION_COLUMNS:
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE teams_posts ADD COLUMN {col_name} {col_def};")


def init_db(db_path: Optional[Union[str, Path]] = None) -> None:
    """
    Initialize database schema (tables, constraints, indexes) and migrate v1.0/v1.1 columns.
    Safe to call multiple times (IF NOT EXISTS).
    """
    with get_db_connection(db_path) as conn:
        for statement in TABLE_SCHEMA_STATEMENTS:
            conn.executescript(statement)
        _migrate_meetings_columns(conn)
        _migrate_teams_posts_columns(conn)
        conn.executescript(CREATE_INDEXES)
