"""Ticket repository with validation, lookup, and status transitions."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from smartassist_ai_support_agent.repositories.base import SQLiteRepository

_ALLOWED_STATUSES = {"open", "in_progress", "resolved", "closed"}
_ALLOWED_TRANSITIONS = {
    "open": {"in_progress", "resolved", "closed"},
    "in_progress": {"resolved", "closed"},
    "resolved": {"closed"},
    "closed": set(),
}
_ALLOWED_CATEGORIES = {"technical", "billing", "account", "other"}


@dataclass(frozen=True)
class TicketRecord(Mapping[str, str | None]):
    id: str
    subject: str
    description: str
    category: str
    status: str
    demo_user_id: str | None
    conversation_id: str | None
    created_at: str
    updated_at: str

    def __getitem__(self, key: str) -> str | None:
        return getattr(self, key)

    def __iter__(self) -> Iterator[str]:
        yield from (
            "id",
            "subject",
            "description",
            "category",
            "status",
            "demo_user_id",
            "conversation_id",
            "created_at",
            "updated_at",
        )

    def __len__(self) -> int:
        return 9

    def to_dict(self) -> dict[str, str | None]:
        return {
            "id": self.id,
            "subject": self.subject,
            "description": self.description,
            "category": self.category,
            "status": self.status,
            "demo_user_id": self.demo_user_id,
            "conversation_id": self.conversation_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class DuplicateTicketError(RuntimeError):
    """Raised when a ticket submission is safely deduplicated."""


@dataclass(frozen=True)
class TicketRepository(SQLiteRepository):
    def create_ticket(
        self,
        subject: str,
        description: str,
        category: str = "other",
        demo_user_id: str | None = None,
        conversation_id: str | None = None,
        status: str = "open",
    ) -> str:
        subject = _normalize_required_text(subject, "subject")
        description = _normalize_required_text(description, "description")
        category = _normalize_category(category)
        if status not in _ALLOWED_STATUSES:
            raise ValueError(f"Unsupported ticket status: {status}")

        now = datetime.now(UTC).isoformat()
        ticket_id = str(uuid4())
        with self.connection() as connection:
            demo_user_row = _lookup_user(connection, demo_user_id)
            conversation_row = _lookup_conversation(connection, conversation_id)
            _validate_ownership(
                demo_user_id, conversation_id, demo_user_row, conversation_row
            )
            duplicate = _find_duplicate_ticket(
                connection,
                subject,
                description,
                category,
                demo_user_id,
                conversation_id,
            )
            if duplicate is not None:
                raise DuplicateTicketError(duplicate["id"])
            connection.execute(
                """
                INSERT INTO tickets (
                    id, conversation_id, subject, description, category, status,
                    demo_user_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket_id,
                    conversation_id,
                    subject,
                    description,
                    category,
                    status,
                    demo_user_id,
                    now,
                    now,
                ),
            )
        return ticket_id

    def get_ticket(self, ticket_id: str) -> TicketRecord | None:
        with self.connection() as connection:
            row = connection.execute(
                """
                SELECT id, subject, description, category, status, demo_user_id,
                       conversation_id, created_at, updated_at
                FROM tickets
                WHERE id = ?
                """,
                (ticket_id,),
            ).fetchone()
        return TicketRecord(**dict(row)) if row else None

    def update_ticket_status(self, ticket_id: str, new_status: str) -> None:
        new_status = _normalize_status(new_status)
        now = datetime.now(UTC).isoformat()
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
                "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
                (new_status, now, ticket_id),
            )

    def get_ticket_status_summary(self, ticket_id: str) -> dict[str, str]:
        ticket = self.get_ticket(ticket_id)
        if ticket is None:
            raise ValueError(f"Unknown ticket_id: {ticket_id}")
        return {
            "ticket_id": ticket.id,
            "status": ticket.status,
            "summary": f"Ticket {ticket.id} is currently {ticket.status}.",
        }


def _normalize_required_text(value: str, field_name: str) -> str:
    normalized = " ".join(value.split())
    if not normalized:
        raise ValueError(f"{field_name} must not be empty")
    return normalized


def _normalize_category(category: str) -> str:
    normalized = _normalize_required_text(category, "category").lower()
    if normalized not in _ALLOWED_CATEGORIES:
        raise ValueError(f"Unsupported ticket category: {category}")
    return normalized


def _normalize_status(status: str) -> str:
    normalized = _normalize_required_text(status, "status").lower()
    if normalized not in _ALLOWED_STATUSES:
        raise ValueError(f"Unsupported ticket status: {status}")
    return normalized


def _lookup_user(connection, user_id: str | None):
    if user_id is None:
        return None
    row = connection.execute(
        "SELECT id FROM demo_users WHERE id = ?", (user_id,)
    ).fetchone()
    if row is None:
        raise ValueError(f"Unknown demo_user_id: {user_id}")
    return row


def _lookup_conversation(connection, conversation_id: str | None):
    if conversation_id is None:
        return None
    row = connection.execute(
        "SELECT id, user_id FROM conversations WHERE id = ?",
        (conversation_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Unknown conversation_id: {conversation_id}")
    return row


def _validate_ownership(
    demo_user_id, conversation_id, demo_user_row, conversation_row
) -> None:
    if (
        demo_user_id is not None
        and conversation_row is not None
        and conversation_row["user_id"] != demo_user_id
    ):
        raise ValueError("demo_user_id must own the supplied conversation_id")
    if (
        conversation_id is not None
        and demo_user_row is not None
        and conversation_row is not None
        and conversation_row["user_id"] != demo_user_id
    ):
        raise ValueError("demo_user_id must own the supplied conversation_id")


def _find_duplicate_ticket(
    connection, subject, description, category, demo_user_id, conversation_id
):
    return connection.execute(
        """
        SELECT id
        FROM tickets
        WHERE subject = ?
          AND description = ?
          AND category = ?
          AND COALESCE(demo_user_id, '') = COALESCE(?, '')
          AND COALESCE(conversation_id, '') = COALESCE(?, '')
          AND status = 'open'
        """,
        (subject, description, category, demo_user_id, conversation_id),
    ).fetchone()
