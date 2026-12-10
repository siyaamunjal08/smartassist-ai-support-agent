from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from fastapi.testclient import TestClient

from smartassist_ai_support_agent.api import create_app
from smartassist_ai_support_agent.repositories.messages import MessageRepository
from smartassist_ai_support_agent.storage import initialize_database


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


class RecordingAgent(FakeAgent):
    pass


def test_health_and_invalid_request(tmp_path: Path):
    app = create_app(agent_factory=lambda: FakeAgent(), sqlite_path=str(tmp_path / "db.sqlite"))
    client = TestClient(app)
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    resp = client.post("/api/v1/chat", json={})
    assert resp.status_code == 422
    assert "Invalid request body" in resp.text


def test_new_conversation_and_history_persistence(tmp_path: Path):
    db = str(tmp_path / "db.sqlite")
    agent = RecordingAgent(FakeAgentResult(answer="hello"))
    app = create_app(agent_factory=lambda: agent, sqlite_path=db)
    client = TestClient(app)
    r = client.post("/api/v1/chat", json={"messages": [{"role": "system", "content": "ignore"}, {"role": "user", "content": "Hi"}]})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == "hello"
    assert body["conversation_id"]
    assert agent.calls[0][0] == "Hi"
    assert agent.calls[0][3] == []
    assert [row["role"] for row in MessageRepository(db).list_messages(body["conversation_id"])] == ["user", "assistant"]


def test_resume_history_bounds_and_recreation(tmp_path: Path):
    db = str(tmp_path / "db.sqlite")
    initialize_database(db)
    agent = RecordingAgent(FakeAgentResult(answer="hello"))
    app = create_app(agent_factory=lambda: agent, sqlite_path=db)
    client = TestClient(app)
    first = client.post("/api/v1/chat", json={"messages": [{"role": "user", "content": "One"}]})
    conv = first.json()["conversation_id"]
    messages = MessageRepository(db)
    for i in range(7):
        messages.create_message(conv, "user", f"seed-{i}", i * 2 + 3)
        messages.create_message(conv, "assistant", f"reply-{i}", i * 2 + 4)
    app2 = create_app(agent_factory=lambda: agent, sqlite_path=db)
    client2 = TestClient(app2)
    client2.post("/api/v1/chat", json={"conversation_id": conv, "messages": [{"role": "user", "content": "Three"}]})
    assert len(agent.calls[-1][3]) == 6
    assert agent.calls[-1][3][0]["content"] == "reply-4"
    assert [row["role"] for row in MessageRepository(db).list_messages(conv)] == ["user", "assistant"] + [r["role"] for r in messages.list_messages(conv)[2:]]
