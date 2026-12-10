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


@dataclass
class FakeTextPart:
    text: str


@dataclass
class FakeContentItem:
    content: list[FakeTextPart]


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


def test_tool_call_then_final_answer_with_citations() -> None:
    responses = FakeResponsesClient([
        FakeResponse(output=[FakeFunctionCall(arguments='{"question":"password reset"}')]),
        FakeResponse(output_text="Use the reset link.") ,
    ])
    retriever = FakeRetriever([
        SearchKnowledgePassage(
            title="Account Reset Help",
            source_path="knowledge/sample_faq/account_reset.md",
            section="Password reset",
            passage='Use the "Forgot password" link.',
        )
    ])
    agent = GroundedAgent(responses, retriever, model="demo")

    result = agent.answer("How do I reset my password?")

    assert result.answer == "Use the reset link."
    assert result.abstained is False
    assert result.citations[0].title == "Account Reset Help"
    assert result.citations[0].source_id.endswith("account_reset.md")
    assert retriever.queries == ["password reset"]


def test_no_evidence_abstains() -> None:
    responses = FakeResponsesClient([
        FakeResponse(output=[FakeFunctionCall(arguments='{"question":"weather forecast"}')]),
        FakeResponse(output_text="I can’t answer confidently from the available knowledge."),
    ])
    retriever = FakeRetriever([], "No indexed support document matched the question.")
    agent = GroundedAgent(responses, retriever, model="demo")

    result = agent.answer("What is the weather?")

    assert result.abstained is True
    assert result.citations == []
    assert "confidently" in result.answer.lower()


def test_malformed_arguments_are_rejected() -> None:
    responses = FakeResponsesClient([FakeResponse(output=[FakeFunctionCall(arguments="not-json")])])
    agent = GroundedAgent(responses, FakeRetriever(), model="demo")

    with pytest.raises(ValueError, match="valid JSON"):
        agent.answer("Help")


def test_unknown_tool_is_rejected() -> None:
    responses = FakeResponsesClient([
        FakeResponse(output=[FakeFunctionCall(name="delete_everything", arguments='{"question":"x"}')])
    ])
    agent = GroundedAgent(responses, FakeRetriever(), model="demo")

    result = agent.answer("Help")
    assert result.abstained is True
    assert "supported knowledge search tool" in result.answer


def test_tool_call_limit_returns_safe_abstention() -> None:
    responses = FakeResponsesClient([
        FakeResponse(output=[FakeFunctionCall(call_id="1", arguments='{"question":"a"}')]),
        FakeResponse(output=[FakeFunctionCall(call_id="2", arguments='{"question":"b"}')]),
        FakeResponse(output=[FakeFunctionCall(call_id="3", arguments='{"question":"c"}')]),
    ])
    agent = GroundedAgent(responses, FakeRetriever([
        SearchKnowledgePassage(title="t", source_path="s", section="sec", passage="p")
    ]), model="demo")

    result = agent.answer("Loop")

    assert result.abstained is True
    assert len(responses.calls) == 3
