"""Local evaluation harness for grounded support workflows."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from smartassist_ai_support_agent.models import Citation


@dataclass(frozen=True)
class EvaluationFixture:
    name: str
    question: str
    expected_answer_contains: tuple[str, ...] = ()
    expected_sources: tuple[str, ...] = ()
    expected_actions: tuple[str, ...] = ()
    unsupported: bool = False
    required_abstain: bool = False


@dataclass(frozen=True)
class EvaluationResult:
    name: str
    passed: bool
    retrieval_hit_rate_at_k: float
    citation_coverage: float
    unsupported_answer: bool
    tool_calls: tuple[str, ...]
    details: dict[str, Any]


@dataclass(frozen=True)
class EvaluationRubric:
    relevance: str
    correctness: str
    source_support: str
    reliability: str
    model_judge_score: float | None = None
    model_judge_note: str | None = None


@dataclass(frozen=True)
class EvaluationSuite:
    fixtures: tuple[EvaluationFixture, ...]

    def run(self, agent: Any, retriever: Any | None = None, k: int = 3) -> list[EvaluationResult]:
        results: list[EvaluationResult] = []
        for fixture in self.fixtures:
            result = agent.answer(fixture.question)
            citations = tuple(getattr(result, "citations", []) or [])
            tool_calls = tuple(call.get("name", "") for call in getattr(result, "tool_calls", []) or [])
            sources = tuple(_citation_source(c) for c in citations)
            hit_rate = _retrieval_hit_rate_at_k(sources, fixture.expected_sources, k)
            coverage = _citation_coverage(citations, fixture.expected_sources)
            unsupported_answer = _is_unsupported_answer(result)
            passed = _pass_fixture(fixture, sources, tool_calls, unsupported_answer, citations)
            results.append(EvaluationResult(name=fixture.name, passed=passed, retrieval_hit_rate_at_k=hit_rate, citation_coverage=coverage, unsupported_answer=unsupported_answer, tool_calls=tool_calls, details={"expected_sources": fixture.expected_sources, "expected_actions": fixture.expected_actions, "answer": getattr(result, "answer", "")}))
        return results


def load_reviewed_fixtures() -> tuple[EvaluationFixture, ...]:
    return (
        EvaluationFixture(name="known-answer-known-source", question="How do I reset my password?", expected_answer_contains=("reset", "password"), expected_sources=("knowledge/sample_faq/account_reset.md",), required_abstain=False),
        EvaluationFixture(name="no-evidence-safe-abstention", question="What is the weather today?", unsupported=True, required_abstain=True),
        EvaluationFixture(name="ticket-action", question="Please create a billing ticket", expected_actions=("create_ticket",)),
        EvaluationFixture(name="escalation-action", question="I need human help now", expected_actions=("escalate_to_human",)),
    )


def _citation_source(citation: Citation) -> str:
    return getattr(citation, "source_id", "")


def _retrieval_hit_rate_at_k(sources: tuple[str, ...], expected_sources: tuple[str, ...], k: int) -> float:
    if not expected_sources:
        return 1.0
    hits = sum(1 for source in expected_sources if source in sources[:k])
    return hits / len(expected_sources)


def _citation_coverage(citations: tuple[Citation, ...], expected_sources: tuple[str, ...]) -> float:
    if not expected_sources:
        return 1.0
    citation_sources = {citation.source_id for citation in citations}
    return sum(1 for source in expected_sources if source in citation_sources) / len(expected_sources)


def _is_unsupported_answer(result: Any) -> bool:
    answer = str(getattr(result, "answer", "")).lower()
    abstained = bool(getattr(result, "abstained", False))
    return abstained or "cannot answer" in answer or "not able to answer" in answer or "no evidence" in answer


def _pass_fixture(fixture: EvaluationFixture, sources: tuple[str, ...], tool_calls: tuple[str, ...], unsupported_answer: bool, citations: tuple[Citation, ...]) -> bool:
    if fixture.unsupported:
        return unsupported_answer and not citations
    if fixture.expected_sources and not all(source in sources for source in fixture.expected_sources):
        return False
    if fixture.expected_actions and tuple(tool_calls) != fixture.expected_actions:
        return False
    return True
