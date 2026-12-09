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
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (conversation_id) REFERENCES conversations (id)
            ON UPDATE CASCADE
            ON DELETE SET NULL,
        CHECK (status IN ('open', 'in_progress', 'resolved', 'closed'))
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
