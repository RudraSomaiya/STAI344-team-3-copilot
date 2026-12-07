"""Database Package (PRD v1.1 §9.2, §9.5 & §12).

Exports SQLite connection helpers, schema definitions, data models,
server-side token encryption, and the DarnDatabase repository interface.
"""

from backend.db.connection import (
    DEFAULT_DB_PATH,
    create_connection,
    get_configured_db_path,
    get_db_connection,
    init_db,
)
from backend.db.crypto import (
    TokenEncryptionError,
    decrypt_tokens,
    encrypt_tokens,
    generate_token_key,
)
from backend.db.models import (
    ActionRecord,
    IntegrationRecord,
    MeetingRecord,
    ProjectTeamsChannelRecord,
    ResultRecord,
    TeamsPostRecord,
)
from backend.db.repository import DarnDatabase
from backend.db.result_store import SqliteActionResultStore

__all__ = [
    "DEFAULT_DB_PATH",
    "create_connection",
    "get_configured_db_path",
    "get_db_connection",
    "init_db",
    "TokenEncryptionError",
    "encrypt_tokens",
    "decrypt_tokens",
    "generate_token_key",
    "MeetingRecord",
    "ActionRecord",
    "ResultRecord",
    "TeamsPostRecord",
    "IntegrationRecord",
    "ProjectTeamsChannelRecord",
    "DarnDatabase",
    "SqliteActionResultStore",
]
