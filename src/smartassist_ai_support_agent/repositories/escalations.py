"""Escalation queue repository for local human-review workflow."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from smartassist_ai_support_agent.repositories.base import SQLiteRepository


@dataclass(frozen=True)
class EscalationQueueRecord:
    escalation_id: str
    conversation_id: str
    ticket_id: str | None
    reason: str
    status: str
    created_at: str


@dataclass(frozen=True)
class EscalationQueueRepository(SQLiteRepository):
    def record_escalation(
        self, conversation_id: str, ticket_id: str | None, reason: str
    ) -> EscalationQueueRecord:
        now = datetime.now(UTC).isoformat()
        escalation_id = str(uuid4())
        with self.connection() as connection:
            row = connection.execute(
                """
                SELECT escalation_id, queue_status, created_at
                FROM escalations
                WHERE conversation_id = ? AND reason = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (conversation_id, reason),
            ).fetchone()
            if row:
                return EscalationQueueRecord(
                    escalation_id=row["escalation_id"],
                    conversation_id=conversation_id,
                    ticket_id=ticket_id,
                    reason=reason,
                    status=row["queue_status"],
                    created_at=row["created_at"],
                )
            connection.execute(
                """
                INSERT INTO escalations (
                    escalation_id, conversation_id, ticket_id, reason, queue_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    escalation_id,
                    conversation_id,
                    ticket_id,
                    reason,
                    "pending_review",
                    now,
                    now,
                ),
            )
        return EscalationQueueRecord(
            escalation_id=escalation_id,
            conversation_id=conversation_id,
            ticket_id=ticket_id,
            reason=reason,
            status="pending_review",
            created_at=now,
        )
