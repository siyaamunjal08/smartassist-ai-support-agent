from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from smartassist_ai_support_agent.repositories import (
    ConversationRepository,
    MessageRepository,
    TicketRepository,
    UserRepository,
)
from smartassist_ai_support_agent.storage import initialize_database


@pytest.fixture()
def sqlite_path(tmp_path: Path) -> Path:
    return tmp_path / "smartassist.db"


def test_initialize_database_is_idempotent_and_preserves_rows(
    sqlite_path: Path,
) -> None:
    initialize_database(str(sqlite_path))
    with sqlite3.connect(sqlite_path) as connection:
        connection.execute(
            "INSERT INTO demo_users (id, display_name, email, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (
                "user-1",
                "Demo User",
                "demo@example.com",
                "2026-01-01T00:00:00Z",
                "2026-01-01T00:00:00Z",
            ),
        )
        connection.commit()

    initialize_database(str(sqlite_path))

    with sqlite3.connect(sqlite_path) as connection:
        row = connection.execute(
            "SELECT COUNT(*) FROM demo_users WHERE id = ?", ("user-1",)
        ).fetchone()
    assert row == (1,)


def test_repositories_support_crud_and_reopen_persistence(sqlite_path: Path) -> None:
    users = UserRepository(str(sqlite_path))
    conversations = ConversationRepository(str(sqlite_path))
    messages = MessageRepository(str(sqlite_path))
    tickets = TicketRepository(str(sqlite_path))

    user_id = users.create_user("Demo User", "demo@example.com")
    conversation_id = conversations.create_conversation(user_id, "Help needed")
    message_1 = messages.create_message(conversation_id, "user", "Hello", 1)
    message_2 = messages.create_message(conversation_id, "assistant", "Hi there", 2)
    ticket_id = tickets.create_ticket(
        subject="Need help",
        description="Something is broken",
        conversation_id=conversation_id,
    )

    assert users.get_user(user_id)["email"] == "demo@example.com"
    assert conversations.get_conversation(conversation_id)["subject"] == "Help needed"
    assert [row["id"] for row in messages.list_messages(conversation_id)] == [
        message_1,
        message_2,
    ]
    assert tickets.get_ticket(ticket_id)["status"] == "open"

    reopened_users = UserRepository(str(sqlite_path))
    reopened_conversations = ConversationRepository(str(sqlite_path))
    reopened_messages = MessageRepository(str(sqlite_path))
    reopened_tickets = TicketRepository(str(sqlite_path))

    assert reopened_users.get_user(user_id)["display_name"] == "Demo User"
    assert (
        reopened_conversations.get_conversation(conversation_id)["user_id"] == user_id
    )
    assert [
        row["sequence_number"]
        for row in reopened_messages.list_messages(conversation_id)
    ] == [1, 2]
    assert reopened_tickets.get_ticket(ticket_id)["conversation_id"] == conversation_id


def test_repositories_reject_invalid_ids(sqlite_path: Path) -> None:
    conversations = ConversationRepository(str(sqlite_path))
    messages = MessageRepository(str(sqlite_path))
    tickets = TicketRepository(str(sqlite_path))

    with pytest.raises(ValueError, match="Unknown user_id"):
        conversations.create_conversation("missing-user")
    with pytest.raises(ValueError, match="Unknown conversation_id"):
        messages.create_message("missing-conversation", "user", "Hello", 1)
    with pytest.raises(ValueError, match="Unknown conversation_id"):
        tickets.create_ticket(
            "Subject", "Description", conversation_id="missing-conversation"
        )
    with pytest.raises(ValueError, match="Unknown conversation_id"):
        messages.list_messages("missing-conversation")


def test_ticket_transitions_are_validated(sqlite_path: Path) -> None:
    users = UserRepository(str(sqlite_path))
    conversations = ConversationRepository(str(sqlite_path))
    tickets = TicketRepository(str(sqlite_path))

    user_id = users.create_user("Demo User", "demo@example.com")
    conversation_id = conversations.create_conversation(user_id, "Help needed")
    ticket_id = tickets.create_ticket(
        "Subject", "Description", conversation_id=conversation_id
    )

    tickets.update_ticket_status(ticket_id, "in_progress")
    tickets.update_ticket_status(ticket_id, "resolved")
    tickets.update_ticket_status(ticket_id, "closed")

    with pytest.raises(ValueError, match="Invalid status transition"):
        tickets.update_ticket_status(ticket_id, "open")
