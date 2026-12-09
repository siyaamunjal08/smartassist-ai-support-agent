"""Ticket repository with allowed status transitions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from smartassist_ai_support_agent.repositories.base import SQLiteRepository

_ALLOWED_STATUSES = {"open", "in_progress", "resolved", "closed"}
_ALLOWED_TRANSITIONS = {
    "open": {"in_progress", "resolved", "closed"},
    "in_progress": {"resolved", "closed"},
    "resolved": {"closed"},
    "closed": set(),
}


@dataclass(frozen=True)
class TicketRepository(SQLiteRepository):
    def create_ticket(
        self,
        subject: str,
        description: str,
        conversation_id: str | None = None,
        status: str = "open",
    ) -> str:
        if status not in _ALLOWED_STATUSES:
            raise ValueError(f"Unsupported ticket status: {status}")

        ticket_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self.connection() as connection:
            if conversation_id is not None:
                conversation_exists = connection.execute(
                    "SELECT 1 FROM conversations WHERE id = ?",
                    (conversation_id,),
                ).fetchone()
                if not conversation_exists:
                    raise ValueError(f"Unknown conversation_id: {conversation_id}")
            connection.execute(
                """
                INSERT INTO tickets (
                    id, conversation_id, subject, description, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (ticket_id, conversation_id, subject, description, status, now, now),
            )
        return ticket_id

    def get_ticket(self, ticket_id: str) -> dict[str, str] | None:
        with self.connection() as connection:
            row = connection.execute(
                """
                SELECT id, conversation_id, subject, description, status, created_at, updated_at
                FROM tickets
                WHERE id = ?
                """,
                (ticket_id,),
            ).fetchone()
        return dict(row) if row else None

    def update_ticket_status(self, ticket_id: str, new_status: str) -> None:
        if new_status not in _ALLOWED_STATUSES:
            raise ValueError(f"Unsupported ticket status: {new_status}")

        now = datetime.now(timezone.utc).isoformat()
        with self.connection() as connection:
            row = connection.execute(
                "SELECT status FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
            if row is None:
                raise ValueError(f"Unknown ticket_id: {ticket_id}")
            current_status = row["status"]
            if new_status not in _ALLOWED_TRANSITIONS[current_status]:
                raise ValueError(
                    f"Invalid status transition: {current_status} -> {new_status}"
                )
            connection.execute(
                """
                UPDATE tickets
                SET status = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_status, now, ticket_id),
            )
