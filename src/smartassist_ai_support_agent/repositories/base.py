"""Shared SQLite repository helpers."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from smartassist_ai_support_agent.storage import get_connection, initialize_database


@dataclass(frozen=True)
class SQLiteRepository:
    """Base class for repositories backed by the local SQLite database."""

    sqlite_path: str | None = None

    @contextmanager
    def connection(self) -> Iterator[object]:
        initialize_database(self.sqlite_path)
        with get_connection(self.sqlite_path) as connection:
            yield connection
