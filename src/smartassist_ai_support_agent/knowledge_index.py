"""Local SQLite FTS5 knowledge indexing and retrieval helpers."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from smartassist_ai_support_agent.storage.database import get_connection

_KNOWLEDGE_TABLE = "knowledge_passages"
_KNOWLEDGE_FTS = "knowledge_passages_fts"


@dataclass(frozen=True)
class KnowledgePassage:
    title: str
    source_path: str
    section: str
    passage: str


@dataclass(frozen=True)
class RetrievalResult:
    passages: list[KnowledgePassage]
    reason: str | None = None


class KnowledgeRetriever:
    def __init__(self, sqlite_path: str | None = None) -> None:
        self._sqlite_path = sqlite_path

    def search(self, question: str, limit: int = 3) -> RetrievalResult:
        normalized = question.strip()
        if not normalized:
            return RetrievalResult(passages=[], reason="Question must not be empty.")

        query = _build_query(normalized)
        if not query:
            return RetrievalResult(
                passages=[],
                reason="No indexed support document matched the question.",
            )

        with get_connection(self._sqlite_path) as connection:
            _ensure_schema(connection)
            rows = connection.execute(
                f"""
                SELECT title, source_path, section, passage
                FROM {_KNOWLEDGE_FTS}
                WHERE {_KNOWLEDGE_FTS} MATCH ?
                ORDER BY bm25({_KNOWLEDGE_FTS})
                LIMIT ?
                """,
                (query, limit),
            ).fetchall()

        passages = [
            KnowledgePassage(
                title=row["title"],
                source_path=row["source_path"],
                section=row["section"],
                passage=row["passage"],
            )
            for row in rows
        ]
        if not passages:
            return RetrievalResult(
                passages=[],
                reason="No indexed support document matched the question.",
            )
        return RetrievalResult(passages=passages)


class KnowledgeIndexer:
    def __init__(self, sqlite_path: str | None = None) -> None:
        self._sqlite_path = sqlite_path

    def index_directory(self, knowledge_dir: str | Path) -> int:
        passages = list(_load_passages(knowledge_dir))
        with get_connection(self._sqlite_path) as connection:
            _ensure_schema(connection)
            connection.execute(f"DELETE FROM {_KNOWLEDGE_TABLE}")
            for passage in passages:
                connection.execute(
                    f"INSERT INTO {_KNOWLEDGE_TABLE} (title, source_path, section, passage) VALUES (?, ?, ?, ?)",
                    (
                        passage.title,
                        passage.source_path,
                        passage.section,
                        passage.passage,
                    ),
                )
        return len(passages)


def _ensure_schema(connection: sqlite3.Connection) -> None:
    connection.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {_KNOWLEDGE_TABLE} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            source_path TEXT NOT NULL,
            section TEXT NOT NULL,
            passage TEXT NOT NULL,
            UNIQUE(title, source_path, section, passage)
        )
        """
    )
    connection.execute(
        f"""
        CREATE VIRTUAL TABLE IF NOT EXISTS {_KNOWLEDGE_FTS}
        USING fts5(
            title,
            source_path,
            section,
            passage,
            content='{_KNOWLEDGE_TABLE}',
            content_rowid='id'
        )
        """
    )
    connection.execute(
        f"""
        CREATE TRIGGER IF NOT EXISTS {_KNOWLEDGE_TABLE}_ai
        AFTER INSERT ON {_KNOWLEDGE_TABLE}
        BEGIN
            INSERT INTO {_KNOWLEDGE_FTS}(rowid, title, source_path, section, passage)
            VALUES (new.id, new.title, new.source_path, new.section, new.passage);
        END
        """
    )
    connection.execute(
        f"""
        CREATE TRIGGER IF NOT EXISTS {_KNOWLEDGE_TABLE}_ad
        AFTER DELETE ON {_KNOWLEDGE_TABLE}
        BEGIN
            INSERT INTO {_KNOWLEDGE_FTS}({_KNOWLEDGE_FTS}, rowid, title, source_path, section, passage)
            VALUES ('delete', old.id, old.title, old.source_path, old.section, old.passage);
        END
        """
    )


def _load_passages(knowledge_dir: str | Path) -> Iterable[KnowledgePassage]:
    for path in sorted(Path(knowledge_dir).rglob("*.md")):
        title = path.stem.replace("_", " ").title()
        current_section = title
        buffer: list[str] = []
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if line.startswith("## "):
                if buffer:
                    yield KnowledgePassage(
                        title=title,
                        source_path=str(path),
                        section=current_section,
                        passage=" ".join(buffer).strip(),
                    )
                    buffer = []
                current_section = line[3:].strip()
            elif line and not line.startswith("# "):
                buffer.append(line)
        if buffer:
            yield KnowledgePassage(
                title=title,
                source_path=str(path),
                section=current_section,
                passage=" ".join(buffer).strip(),
            )


def _build_query(question: str) -> str:
    tokens = [token for token in re.findall(r"[A-Za-z0-9]+", question.lower()) if len(token) > 2]
    return " OR ".join(tokens) if tokens else ""
