"""SQLite storage helpers for SmartAssist."""

from .database import DEFAULT_SQLITE_PATH, get_connection, initialize_database

__all__ = ["DEFAULT_SQLITE_PATH", "get_connection", "initialize_database"]
