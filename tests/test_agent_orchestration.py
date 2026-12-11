from __future__ import annotations

from dataclasses import dataclass

import pytest

from smartassist_ai_support_agent.agent_orchestration import GroundedAgent
from smartassist_ai_support_agent.models import SearchKnowledgePassage


@dataclass
class FakeResponse:
    output: list[object] | None = None
    output_text: str | None = None


@dataclass
class FakeFunctionCall:
    type: str = "function_call"
    name: str = "search_knowledge"
    arguments: str = "{}"
    call_id: str = "call-1"


class FakeResponsesClient:
    def __init__(self, responses: list[object]) -> None:
        self.responses = responses
        self.calls: list[dict[str, object]] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


class FakeRetriever:
    def __init__(self, passages=None, reason=None):
        self.passages = passages or []
        self.reason = reason
        self.queries: list[str] = []

    def search(self, question: str, limit: int = 3):
        self.queries.append(question)
        return type("Result", (), {"passages": self.passages, "reason": self.reason})()


class FakeTicketService:
    def __init__(self) -> None:
        self.created = []
        self.summaries = []

    def create_ticket(self, **kwargs):
        self.created.append(kwargs)
        return "ticket-123"

    def get_ticket_status_summary(self, ticket_id: str):
        self.summaries.append(ticket_id)
        return {
            "ticket_id": ticket_id,
            "status": "open",
            "summary": "Ticket ticket-123 is currently open.",
        }


class FakeEscalationQueue:
    def __init__(self) -> None:
        self.records = []

    def record_escalation(self, **kwargs):
        record = {
            "escalation_id": f"esc-{len(self.records) + 1}",
            "status": "pending_review",
            "created_at": "2026-01-01T00:00:00Z",
            **kwargs,
        }
        self.records.append(record)
        return type("Record", (), record)()


def test_tool_call_then_final_answer_with_citations() -> None:
    responses = FakeResponsesClient(
        [
            FakeResponse(
                output=[FakeFunctionCall(arguments='{"question":"password reset"}')]
            ),
            FakeResponse(output_text="Use the reset link."),
        ]
    )
    retriever = FakeRetriever(
        [
            SearchKnowledgePassage(
                title="Account Reset Help",
                source_path="knowledge/sample_faq/account_reset.md",
                section="Password reset",
                passage='Use the "Forgot password" link.',
            )
        ]
    )
    agent = GroundedAgent(responses, retriever, model="demo")

    result = agent.answer(
        "How do I reset my password?",
        history=[{"role": "assistant", "content": "How can I help?"}],
    )

    assert [item["type"] for item in responses.calls[0]["input"][:3]] == [
        "message",
        "message",
        "message",
    ]
    assert responses.calls[1]["input"][-1]["type"] == "function_call_output"
    assert result.answer == "Use the reset link."
    assert result.abstained is False
    assert result.citations[0].title == "Account Reset Help"
    assert result.citations[0].source_id.endswith("account_reset.md")
    assert retriever.queries == ["password reset"]


def test_no_evidence_abstains() -> None:
    responses = FakeResponsesClient(
        [
            FakeResponse(
                output=[FakeFunctionCall(arguments='{"question":"weather forecast"}')]
            ),
            FakeResponse(
                output_text="I can’t answer confidently from the available knowledge."
            ),
        ]
    )
    retriever = FakeRetriever([], "No indexed support document matched the question.")
    agent = GroundedAgent(responses, retriever, model="demo")

    result = agent.answer("What is the weather?")

    assert result.abstained is True
    assert result.citations == []
    assert "confidently" in result.answer.lower()


def test_malformed_arguments_are_rejected() -> None:
    responses = FakeResponsesClient(
        [FakeResponse(output=[FakeFunctionCall(arguments="not-json")])]
    )
    agent = GroundedAgent(responses, FakeRetriever(), model="demo")

    with pytest.raises(ValueError, match="valid JSON"):
        agent.answer("Help")


def test_unknown_tool_is_rejected() -> None:
    responses = FakeResponsesClient(
        [
            FakeResponse(
                output=[
                    FakeFunctionCall(
                        name="delete_everything", arguments='{"question":"x"}'
                    )
                ]
            )
        ]
    )
    agent = GroundedAgent(responses, FakeRetriever(), model="demo")

    result = agent.answer("Help")
    assert result.abstained is True
    assert "supported SmartAssist tools" in result.answer


def test_tool_call_limit_returns_safe_abstention() -> None:
    responses = FakeResponsesClient(
        [
            FakeResponse(
                output=[FakeFunctionCall(call_id="1", arguments='{"question":"a"}')]
            ),
            FakeResponse(
                output=[FakeFunctionCall(call_id="2", arguments='{"question":"b"}')]
            ),
            FakeResponse(
                output=[FakeFunctionCall(call_id="3", arguments='{"question":"c"}')]
            ),
            FakeResponse(
                output=[FakeFunctionCall(call_id="4", arguments='{"question":"d"}')]
            ),
        ]
    )
    agent = GroundedAgent(
        responses,
        FakeRetriever(
            [
                SearchKnowledgePassage(
                    title="t", source_path="s", section="sec", passage="p"
                )
            ]
        ),
        model="demo",
    )

    result = agent.answer("Loop")

    assert result.abstained is True
    assert len(responses.calls) == 4


def test_ticket_creation_requires_consent() -> None:
    responses = FakeResponsesClient(
        [
            FakeResponse(
                output=[
                    FakeFunctionCall(
                        name="create_ticket",
                        arguments='{"subject":"Need help","description":"Broken","consent":false}',
                    )
                ]
            )
        ]
    )
    ticket_service = FakeTicketService()
    agent = GroundedAgent(
        responses, FakeRetriever(), ticket_service=ticket_service, model="demo"
    )

    result = agent.answer("Create a ticket")

    assert result.abstained is True
    assert ticket_service.created == []
    assert "confirm" in result.answer.lower()


def test_ticket_creation_uses_explicit_consent() -> None:
    responses = FakeResponsesClient(
        [
            FakeResponse(
                output=[
                    FakeFunctionCall(
                        name="create_ticket",
                        arguments='{"subject":"Need help","description":"Broken","category":"billing","consent":true,"conversation_id":"conv-1"}',
                    )
                ]
            ),
        ]
    )
    ticket_service = FakeTicketService()
    agent = GroundedAgent(
        responses, FakeRetriever(), ticket_service=ticket_service, model="demo"
    )

    result = agent.answer(
        "Please create a ticket",
        ticket_intent=True,
        ticket_consent=True,
        demo_user_id="actual-user",
        conversation_id="actual-conversation",
    )

    assert ticket_service.created[0]["category"] == "billing"
    assert ticket_service.created[0]["demo_user_id"] == "actual-user"
    assert ticket_service.created[0]["conversation_id"] == "actual-conversation"
    assert result.ticket_id == "ticket-123"
    assert result.answer == "Ticket ticket-123 has been created and is currently open."
    assert len(responses.calls) == 1


def test_status_lookup_uses_safe_summary_only() -> None:
    responses = FakeResponsesClient(
        [
            FakeResponse(
                output=[
                    FakeFunctionCall(
                        name="get_ticket_status", arguments='{"ticket_id":"ticket-123"}'
                    )
                ]
            ),
            FakeResponse(output_text="Your ticket is open."),
        ]
    )
    ticket_service = FakeTicketService()
    agent = GroundedAgent(
        responses, FakeRetriever(), ticket_service=ticket_service, model="demo"
    )

    result = agent.answer("What is my ticket status?")

    assert result.citations == []
    assert ticket_service.summaries == ["ticket-123"]


def test_escalation_records_queue_entry_and_no_false_contact_claim() -> None:
    responses = FakeResponsesClient(
        [
            FakeResponse(
                output=[
                    FakeFunctionCall(
                        name="escalate_to_human",
                        arguments='{"conversation_id":"conv-1","reason":"Missing evidence","trigger":"missing_evidence"}',
                    )
                ]
            ),
            FakeResponse(output_text="Your case is pending human review."),
        ]
    )
    queue = FakeEscalationQueue()
    agent = GroundedAgent(
        responses,
        FakeRetriever([], "No indexed support document matched the question."),
        escalation_queue=queue,
        model="demo",
    )

    result = agent.answer("Need help but no evidence")

    assert queue.records[0]["conversation_id"] == "conv-1"
    assert "pending human review" in result.answer.lower()
    assert "contacted" not in result.answer.lower()
