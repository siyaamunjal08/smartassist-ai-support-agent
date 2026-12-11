from __future__ import annotations

from dataclasses import dataclass

from fastapi.testclient import TestClient

from smartassist_ai_support_agent.api import create_app


@dataclass
class FakeAgentResult:
    answer: str = "ok"
    citations: list[dict] | None = None
    ticket_id: str | None = None
    escalation_requested: bool = False
    escalation_id: str | None = None
    escalation_status: str | None = None


class FakeAgent:
    def __init__(self, result: FakeAgentResult | None = None):
        self.result = result or FakeAgentResult()
        self.calls = []

    def answer(self, question: str, **kwargs):
        self.calls.append((question, kwargs))
        return self.result


class FakeAgentFactory:
    def __init__(self, agent: FakeAgent):
        self.agent = agent

    def __call__(self):
        return self.agent


def test_health_endpoint_returns_ok():
    client = TestClient(
        create_app(agent_factory=FakeAgentFactory(FakeAgent()), sqlite_path=":memory:")
    )
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
