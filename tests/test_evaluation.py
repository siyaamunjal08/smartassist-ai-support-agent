from __future__ import annotations

from dataclasses import dataclass

import pytest

from smartassist_ai_support_agent.evaluation import EvaluationFixture, EvaluationRubric, EvaluationSuite, load_reviewed_fixtures
from smartassist_ai_support_agent.models import Citation


@dataclass
class FakeEvalResult:
    answer: str
    citations: list[Citation]
    tool_calls: list[dict]
    abstained: bool = False


class FakeAgent:
    def __init__(self, responses: dict[str, FakeEvalResult]):
        self.responses = responses

    def answer(self, question: str, **kwargs):
        return self.responses[question]


def test_fixture_set_includes_required_cases():
    fixtures = load_reviewed_fixtures()
    names = {fixture.name for fixture in fixtures}
    assert {"known-answer-known-source", "no-evidence-safe-abstention", "ticket-action", "escalation-action"}.issubset(names)


def test_metric_calculations_and_expected_actions():
    fixtures = load_reviewed_fixtures()
    suite = EvaluationSuite(fixtures)
    agent = FakeAgent({
        "How do I reset my password?": FakeEvalResult(answer="reset your password", citations=[Citation(source_id="knowledge/sample_faq/account_reset.md", title="Account Reset Help", snippet="Use Forgot password")], tool_calls=[]),
        "What is the weather today?": FakeEvalResult(answer="I cannot answer confidently", citations=[], tool_calls=[], abstained=True),
        "Please create a billing ticket": FakeEvalResult(answer="ticket created", citations=[], tool_calls=[{"name": "create_ticket"}]),
        "I need human help now": FakeEvalResult(answer="pending human review", citations=[], tool_calls=[{"name": "escalate_to_human"}], abstained=True),
    })
    results = suite.run(agent)
    known = next(result for result in results if result.name == "known-answer-known-source")
    assert known.retrieval_hit_rate_at_k == 1.0
    assert known.citation_coverage == 1.0
    no_evidence = next(result for result in results if result.name == "no-evidence-safe-abstention")
    assert no_evidence.unsupported_answer is True
    ticket = next(result for result in results if result.name == "ticket-action")
    assert ticket.tool_calls == ("create_ticket",)
    esc = next(result for result in results if result.name == "escalation-action")
    assert esc.tool_calls == ("escalate_to_human",)


def test_regression_failure_missing_required_source():
    suite = EvaluationSuite((EvaluationFixture(name="known", question="How do I reset my password?", expected_sources=("knowledge/sample_faq/account_reset.md",)),))
    agent = FakeAgent({"How do I reset my password?": FakeEvalResult(answer="reset", citations=[], tool_calls=[])})
    result = suite.run(agent)[0]
    assert result.passed is False
    assert result.citation_coverage == 0.0


def test_human_review_rubric_optional_judge_not_ground_truth():
    rubric = EvaluationRubric(relevance="Clear and relevant", correctness="Matches expected behavior", source_support="Cites expected source", reliability="Stable and safe", model_judge_score=0.9, model_judge_note="Optional only")
    assert rubric.model_judge_score == 0.9
    assert rubric.model_judge_note == "Optional only"
