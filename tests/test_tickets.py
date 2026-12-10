from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from smartassist_ai_support_agent.repositories.tickets import DuplicateTicketError, TicketRepository
from smartassist_ai_support_agent.storage.database import initialize_database


@pytest.fixture()
def sqlite_path(tmp_path: Path) -> str:
    return str(tmp_path / "tickets.db")


@pytest.fixture()
def repo(sqlite_path: str) -> TicketRepository:
    initialize_database(sqlite_path)
    with TicketRepository(sqlite_path).connection() as connection:
        connection.execute(
            "INSERT INTO demo_users (id, display_name, email, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            ("user-1", "Demo User", "demo@example.test", "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
        )
        connection.execute(
            "INSERT INTO conversations (id, user_id, subject, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            ("conv-1", "user-1", "Billing issue", "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
        )
    return TicketRepository(sqlite_path)


def test_create_lookup_and_status_summary(repo: TicketRepository) -> None:
    ticket_id = repo.create_ticket(
        subject="Refund request",
        description="Please check a duplicate charge.",
        category="billing",
        demo_user_id="user-1",
        conversation_id="conv-1",
    )

    ticket = repo.get_ticket(ticket_id)
    assert ticket is not None
    assert ticket.id == ticket_id
    assert ticket.subject == "Refund request"
    assert ticket.category == "billing"
    assert ticket.status == "open"
    assert ticket.demo_user_id == "user-1"
    assert ticket.conversation_id == "conv-1"

    summary = repo.get_ticket_status_summary(ticket_id)
    assert summary == {
        "ticket_id": ticket_id,
        "status": "open",
        "summary": f"Ticket {ticket_id} is currently open.",
    }


def test_status_transitions(repo: TicketRepository) -> None:
    ticket_id = repo.create_ticket(
        subject="Access issue",
        description="The account is locked.",
        category="account",
        demo_user_id="user-1",
        conversation_id="conv-1",
    )

    repo.update_ticket_status(ticket_id, "in_progress")
    assert repo.get_ticket(ticket_id).status == "in_progress"

    repo.update_ticket_status(ticket_id, "resolved")
    assert repo.get_ticket(ticket_id).status == "resolved"

    repo.update_ticket_status(ticket_id, "closed")
    assert repo.get_ticket(ticket_id).status == "closed"


@pytest.mark.parametrize(
    "kwargs,expected",
    [
        ({"subject": "   ", "description": "x", "category": "billing"}, "subject must not be empty"),
        ({"subject": "x", "description": "   ", "category": "billing"}, "description must not be empty"),
        ({"subject": "x", "description": "y", "category": "bad"}, "Unsupported ticket category"),
        ({"subject": "x", "description": "y", "category": "billing", "demo_user_id": "missing"}, "Unknown demo_user_id"),
        ({"subject": "x", "description": "y", "category": "billing", "conversation_id": "missing"}, "Unknown conversation_id"),
    ],
)
def test_bad_fields_and_ids(repo: TicketRepository, kwargs: dict[str, str], expected: str) -> None:
    with pytest.raises(ValueError, match=expected):
        repo.create_ticket(**kwargs)


def test_user_and_conversation_must_match(repo: TicketRepository) -> None:
    with TicketRepository(repo.sqlite_path).connection() as connection:
        connection.execute(
            "INSERT INTO demo_users (id, display_name, email, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            ("user-2", "Other User", "other@example.test", "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
        )

    with pytest.raises(ValueError, match="must own the supplied conversation_id"):
        repo.create_ticket(
            subject="Mismatch",
            description="ownership check",
            category="technical",
            demo_user_id="user-2",
            conversation_id="conv-1",
        )


def test_duplicate_submissions_are_safely_detected(repo: TicketRepository) -> None:
    ticket_id = repo.create_ticket(
        subject="Duplicate request",
        description="Need help with a repeated submission.",
        category="technical",
        demo_user_id="user-1",
        conversation_id="conv-1",
    )

    with pytest.raises(DuplicateTicketError) as excinfo:
        repo.create_ticket(
            subject="Duplicate request",
            description="Need help with a repeated submission.",
            category="technical",
            demo_user_id="user-1",
            conversation_id="conv-1",
        )

    assert str(excinfo.value) == ticket_id


def test_invalid_transition_and_unknown_id(repo: TicketRepository) -> None:
    ticket_id = repo.create_ticket(
        subject="Transition test",
        description="Please track state changes.",
        category="other",
        demo_user_id="user-1",
        conversation_id="conv-1",
    )

    repo.update_ticket_status(ticket_id, "resolved")
    with pytest.raises(ValueError, match="Invalid status transition: resolved -> in_progress"):
        repo.update_ticket_status(ticket_id, "in_progress")

    with pytest.raises(ValueError, match="Unknown ticket_id"):
        repo.update_ticket_status(str(uuid4()), "closed")
    with pytest.raises(ValueError, match="Unknown ticket_id"):
        repo.get_ticket_status_summary(str(uuid4()))
