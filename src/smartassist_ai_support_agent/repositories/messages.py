"""Message repository with chronological reads."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from smartassist_ai_support_agent.repositories.base import SQLiteRepository

_ALLOWED_ROLES = {"system", "user", "assistant"}


@dataclass(frozen=True)
class MessageRepository(SQLiteRepository):
    def create_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        sequence_number: int,
    ) -> str:
        if role not in _ALLOWED_ROLES:
            raise ValueError(f"Unsupported role: {role}")

        message_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self.connection() as connection:
            conversation_exists = connection.execute(
                "SELECT 1 FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
            if not conversation_exists:
                raise ValueError(f"Unknown conversation_id: {conversation_id}")
            connection.execute(
                """
                INSERT INTO messages (
                    id, conversation_id, role, content, sequence_number, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (message_id, conversation_id, role, content, sequence_number, now),
            )
        return message_id

    def list_messages(self, conversation_id: str) -> list[dict[str, str]]:
        with self.connection() as connection:
            conversation_exists = connection.execute(
                "SELECT 1 FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
            if not conversation_exists:
                raise ValueError(f"Unknown conversation_id: {conversation_id}")
            rows = connection.execute(
                """
                SELECT id, conversation_id, role, content, sequence_number, created_at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY sequence_number ASC, created_at ASC, id ASC
                """,
                (conversation_id,),
            ).fetchall()
        return [dict(row) for row in rows]
