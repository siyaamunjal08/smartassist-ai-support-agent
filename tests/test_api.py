from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from fastapi.testclient import TestClient

from smartassist_ai_support_agent.api import create_app
from smartassist_ai_support_agent.repositories.messages import MessageRepository


@dataclass
class FakeAgentResult:
    answer: str = "ok"
    citations: list[dict] | None = None
    ticket_id: str | None = None
    escalation_requested: bool = False


class FakeAgent:
    def __init__(self, result: FakeAgentResult | None = None):
        self.calls = []
        self.result = result or FakeAgentResult(answer="hello")

    def answer(self, question: str, ticket_intent: bool = False, ticket_consent: bool = False, history=None):
        self.calls.append((question, ticket_intent, ticket_consent, history))
        return self.result


def test_health_and_invalid_request(tmp_path: Path):
    app = create_app(agent_factory=lambda: FakeAgent(), sqlite_path=str(tmp_path / "db.sqlite"))
    client = TestClient(app)
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    resp = client.post("/api/v1/chat", json={})
    assert resp.status_code == 422
    assert "Invalid request body" in resp.text


def test_new_conversation_and_history_persistence(tmp_path: Path):
    db = str(tmp_path / "db.sqlite")
    app = create_app(agent_factory=lambda: FakeAgent(), sqlite_path=db)
    client = TestClient(app)
    r = client.post("/api/v1/chat", json={"messages": [{"role": "user", "content": "Hi"}]})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == "hello"
    assert body["conversation_id"]
    assert [row["role"] for row in MessageRepository(db).list_messages(body["conversation_id"])] == ["user", "assistant"]


def test_resume_history_bounds_and_recreation(tmp_path: Path):
    db = str(tmp_path / "db.sqlite")
    app = create_app(agent_factory=lambda: FakeAgent(), sqlite_path=db)
    client = TestClient(app)
    first = client.post("/api/v1/chat", json={"messages": [{"role": "user", "content": "One"}]})
    conv = first.json()["conversation_id"]
    client.post("/api/v1/chat", json={"conversation_id": conv, "messages": [{"role": "user", "content": "Two"}]})
    app2 = create_app(agent_factory=lambda: FakeAgent(), sqlite_path=db)
    client2 = TestClient(app2)
    client2.post("/api/v1/chat", json={"conversation_id": conv, "messages": [{"role": "user", "content": "Three"}]})
    assert [row["role"] for row in MessageRepository(db).list_messages(conv)] == ["user", "assistant", "user", "assistant", "user", "assistant"]
