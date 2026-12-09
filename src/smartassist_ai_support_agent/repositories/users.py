"""User repository for synthetic demo identities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from smartassist_ai_support_agent.repositories.base import SQLiteRepository


@dataclass(frozen=True)
class UserRepository(SQLiteRepository):
    def create_user(self, display_name: str, email: str) -> str:
        user_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self.connection() as connection:
            connection.execute(
                """
                INSERT INTO demo_users (id, display_name, email, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, display_name, email, now, now),
            )
        return user_id

    def get_user(self, user_id: str) -> dict[str, str] | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT id, display_name, email, created_at, updated_at FROM demo_users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return dict(row) if row else None
