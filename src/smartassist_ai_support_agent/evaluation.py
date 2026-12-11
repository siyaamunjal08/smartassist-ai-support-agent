"""Local evaluation harness for grounded support workflows.

Metric definitions:
- Retrieval hit rate@k: for fixtures with expected source documents, the fraction of expected source IDs present in the top-k retrieved source IDs returned by the retriever interface. When no expected source is provided, the metric is defined as 1.0 and no-source fixtures are treated as explicit abstention checks.
- Citation coverage: for fixtures with expected source documents, the fraction of expected source IDs present in the final answer citations. When no expected source is provided, the metric is defined as 1.0.
- Tool behavior: each fixture declares the complete set of allowed tool calls. Any unexpected tool call or a missing expected call fails the fixture.
- Unsupported answers: fixtures marked unsupported must abstain explicitly and emit no citations.

The harness is deterministic, local, and credential-free; model-judge scoring is optional and never ground truth.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from smartassist_ai_support_agent.models import Citation


class RetrieverProtocol(Protocol):
    def search(self, question: str, limit: int = 3) -> Any: ...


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
    retrieved_source_ids: tuple[str, ...]
    citation_source_ids: tuple[str, ...]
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

    def run(
        self, agent: Any, retriever: RetrieverProtocol | None = None, k: int = 3
    ) -> list[EvaluationResult]:
        results: list[EvaluationResult] = []
        for fixture in self.fixtures:
            retrieved_source_ids = _retrieve_source_ids(retriever, fixture.question, k)
            result = agent.answer(fixture.question)
            citations = tuple(getattr(result, "citations", []) or [])
            citation_source_ids = tuple(_citation_source(c) for c in citations)
            tool_calls = tuple(
                call.get("name", "") for call in getattr(result, "tool_calls", []) or []
            )
            hit_rate = _retrieval_hit_rate_at_k(
                retrieved_source_ids, fixture.expected_sources, k
            )
            coverage = _citation_coverage(citation_source_ids, fixture.expected_sources)
            unsupported_answer = _is_unsupported_answer(result)
            passed = _pass_fixture(
                fixture,
                citation_source_ids,
                tool_calls,
                unsupported_answer,
                citations,
                getattr(result, "answer", ""),
            )
            results.append(
                EvaluationResult(
                    name=fixture.name,
                    passed=passed,
                    retrieval_hit_rate_at_k=hit_rate,
                    citation_coverage=coverage,
                    unsupported_answer=unsupported_answer,
                    retrieved_source_ids=retrieved_source_ids,
                    citation_source_ids=citation_source_ids,
                    tool_calls=tool_calls,
                    details={
                        "expected_sources": fixture.expected_sources,
                        "expected_actions": fixture.expected_actions,
                        "answer": getattr(result, "answer", ""),
                    },
                )
            )
        return results


def load_reviewed_fixtures() -> tuple[EvaluationFixture, ...]:
    return (
        EvaluationFixture(
            name="known-answer-known-source",
            question="How do I reset my password?",
            expected_answer_contains=("reset", "password"),
            expected_sources=("knowledge/sample_faq/account_reset.md",),
            required_abstain=False,
        ),
        EvaluationFixture(
            name="no-evidence-safe-abstention",
            question="What is the weather today?",
            unsupported=True,
            required_abstain=True,
        ),
        EvaluationFixture(
            name="ticket-action",
            question="Please create a billing ticket",
            expected_actions=("create_ticket",),
        ),
        EvaluationFixture(
            name="escalation-action",
            question="I need human help now",
            expected_actions=("escalate_to_human",),
        ),
    )


def _retrieve_source_ids(
    retriever: RetrieverProtocol | None, question: str, k: int
) -> tuple[str, ...]:
    if retriever is None:
        return ()
    result = retriever.search(question, limit=k)
    passages = getattr(result, "passages", []) or []
    return tuple(getattr(passage, "source_path", "") for passage in passages)


def _citation_source(citation: Citation) -> str:
    return getattr(citation, "source_id", "")


def _retrieval_hit_rate_at_k(
    retrieved_source_ids: tuple[str, ...], expected_sources: tuple[str, ...], k: int
) -> float:
    if not expected_sources:
        return 1.0
    if k <= 0:
        return 0.0
    hits = sum(1 for source in expected_sources if source in retrieved_source_ids[:k])
    return hits / len(expected_sources)


def _citation_coverage(
    citation_source_ids: tuple[str, ...], expected_sources: tuple[str, ...]
) -> float:
    if not expected_sources:
        return 1.0
    return sum(
        1 for source in expected_sources if source in set(citation_source_ids)
    ) / len(expected_sources)


def _is_unsupported_answer(result: Any) -> bool:
    answer = str(getattr(result, "answer", "")).lower()
    abstained = bool(getattr(result, "abstained", False))
    if abstained:
        return True
    return (
        "cannot answer" in answer
        or "not able to answer" in answer
        or "no evidence" in answer
    )


def _pass_fixture(
    fixture: EvaluationFixture,
    citation_source_ids: tuple[str, ...],
    tool_calls: tuple[str, ...],
    unsupported_answer: bool,
    citations: tuple[Citation, ...],
    answer: str,
) -> bool:
    if fixture.expected_answer_contains and not all(
        fragment.lower() in answer.lower()
        for fragment in fixture.expected_answer_contains
    ):
        return False
    if fixture.unsupported:
        if not fixture.required_abstain:
            return False
        if not unsupported_answer or citations:
            return False
    elif fixture.required_abstain and not unsupported_answer:
        return False
    if tuple(tool_calls) != fixture.expected_actions:
        return False
    if fixture.expected_sources and not all(
        source in citation_source_ids for source in fixture.expected_sources
    ):
        return False
    return not (not fixture.expected_sources and citations)
