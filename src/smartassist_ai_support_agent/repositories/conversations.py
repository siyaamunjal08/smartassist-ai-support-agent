"""Conversation repository for demo support threads."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from smartassist_ai_support_agent.repositories.base import SQLiteRepository


@dataclass(frozen=True)
class ConversationRepository(SQLiteRepository):
    def create_conversation(self, user_id: str, subject: str | None = None) -> str:
        conversation_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self.connection() as connection:
            user_exists = connection.execute(
                "SELECT 1 FROM demo_users WHERE id = ?",
                (user_id,),
            ).fetchone()
            if not user_exists:
                raise ValueError(f"Unknown user_id: {user_id}")
            connection.execute(
                """
                INSERT INTO conversations (id, user_id, subject, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (conversation_id, user_id, subject, now, now),
            )
        return conversation_id

    def get_conversation(self, conversation_id: str) -> dict[str, str] | None:
        with self.connection() as connection:
            row = connection.execute(
                """
                SELECT id, user_id, subject, created_at, updated_at
                FROM conversations
                WHERE id = ?
                """,
                (conversation_id,),
            ).fetchone()
        return dict(row) if row else None
