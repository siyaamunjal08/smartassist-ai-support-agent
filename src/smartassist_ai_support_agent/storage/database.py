"""Reusable SQLite connection and schema initialization helpers."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Final

from smartassist_ai_support_agent.config import load_config

DEFAULT_SQLITE_PATH: Final[str] = "./data/smartassist.db"

_ALLOWED_TICKET_STATUSES: Final[tuple[str, ...]] = (
    "open",
    "in_progress",
    "resolved",
    "closed",
)

_SCHEMA_STATEMENTS: Final[tuple[str, ...]] = (
    """
    CREATE TABLE IF NOT EXISTS demo_users (
        id TEXT PRIMARY KEY,
        display_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS conversations (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        subject TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES demo_users (id)
            ON UPDATE CASCADE
            ON DELETE RESTRICT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS messages (
        id TEXT PRIMARY KEY,
        conversation_id TEXT NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        sequence_number INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (conversation_id) REFERENCES conversations (id)
            ON UPDATE CASCADE
            ON DELETE CASCADE,
        UNIQUE (conversation_id, sequence_number)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tickets (
        id TEXT PRIMARY KEY,
        conversation_id TEXT,
        subject TEXT NOT NULL,
        description TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'other',
        status TEXT NOT NULL,
        demo_user_id TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (conversation_id) REFERENCES conversations (id)
            ON UPDATE CASCADE
            ON DELETE SET NULL,
        FOREIGN KEY (demo_user_id) REFERENCES demo_users (id)
            ON UPDATE CASCADE
            ON DELETE SET NULL,
        CHECK (status IN ('open', 'in_progress', 'resolved', 'closed')),
        CHECK (category IN ('technical', 'billing', 'account', 'other'))
    )
    """,
)


def resolve_sqlite_path(sqlite_path: str | None = None) -> str:
    """Return the configured SQLite path, falling back to the app default."""

    if sqlite_path:
        return sqlite_path

    try:
        return load_config().sqlite_path
    except Exception:
        return DEFAULT_SQLITE_PATH


def get_connection(sqlite_path: str | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled."""

    path = Path(resolve_sqlite_path(sqlite_path))
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(sqlite_path: str | None = None) -> None:
    """Create the local demo schema without disturbing existing rows."""

    with get_connection(sqlite_path) as connection:
        for statement in _SCHEMA_STATEMENTS:
            connection.execute(statement)
        _migrate_tickets_table(connection)


def _migrate_tickets_table(connection: sqlite3.Connection) -> None:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(tickets)")}
    if not columns:
        return
    additions = []
    if "category" not in columns:
        additions.append("ALTER TABLE tickets ADD COLUMN category TEXT NOT NULL DEFAULT 'other'")
    if "demo_user_id" not in columns:
        additions.append("ALTER TABLE tickets ADD COLUMN demo_user_id TEXT")
    for statement in additions:
        connection.execute(statement)
