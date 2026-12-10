from __future__ import annotations

from smartassist_ai_support_agent.repositories.tickets import (
    DuplicateTicketError,
    TicketRepository,
)


def test_ticket_exports_are_available():
    assert DuplicateTicketError is not None
    assert TicketRepository is not None
