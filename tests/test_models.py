from __future__ import annotations

import pytest
from pydantic import ValidationError

from smartassist_ai_support_agent.models import (
    Citation,
    ChatMessage,
    ChatRequest,
    ChatResponse,
    EscalationRequest,
    TicketCreateRequest,
    TicketStatusResponse,
)


def test_chat_request_requires_at_least_one_message() -> None:
    with pytest.raises(ValidationError):
        ChatRequest(messages=[])


def test_chat_response_defaults_are_safe() -> None:
    response = ChatResponse(answer="Thanks")

    assert response.citations == []
    assert response.ticket_id is None
    assert response.escalation_requested is False


def test_contract_models_accept_minimal_valid_data() -> None:
    message = ChatMessage(role="user", content="Hello")
    citation = Citation(source_id="faq-1", title="FAQ", snippet="Helpful text")
    ticket = TicketCreateRequest(subject="Need help", description="Details")
    status = TicketStatusResponse(ticket_id="T-1", status="open")
    escalation = EscalationRequest(conversation_id="c-1", reason="Need a human")

    request = ChatRequest(messages=[message])
    response = ChatResponse(answer="Hi", citations=[citation], ticket_id="T-1")

    assert request.messages[0] == message
    assert response.citations[0] == citation
    assert ticket.subject == "Need help"
    assert status.status == "open"
    assert escalation.reason == "Need a human"
