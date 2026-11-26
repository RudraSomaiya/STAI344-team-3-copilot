"""Database Package (PRD §9.2 & §9.5).

Exports SQLite connection helpers, schema definitions, data models,
and the DarnDatabase repository interface.
"""

from backend.db.connection import (
    DEFAULT_DB_PATH,
    create_connection,
    get_configured_db_path,
    get_db_connection,
    init_db,
)
from backend.db.models import ActionRecord, MeetingRecord, ResultRecord
from backend.db.repository import DarnDatabase
from backend.db.result_store import SqliteActionResultStore

__all__ = [
    "DEFAULT_DB_PATH",
    "create_connection",
    "get_configured_db_path",
    "get_db_connection",
    "init_db",
    "MeetingRecord",
    "ActionRecord",
    "ResultRecord",
    "DarnDatabase",
    "SqliteActionResultStore",
]
