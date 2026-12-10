from __future__ import annotations

import uuid
from typing import Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from smartassist_ai_support_agent.agent_orchestration import GroundedAgent
from smartassist_ai_support_agent.config import load_config
from smartassist_ai_support_agent.foundry_client import FoundryModelClient
from smartassist_ai_support_agent.knowledge_index import KnowledgeIndexer, KnowledgeRetriever
from smartassist_ai_support_agent.models import ChatRequest, ChatResponse
from smartassist_ai_support_agent.repositories import ConversationRepository, TicketRepository, UserRepository
from smartassist_ai_support_agent.storage import initialize_database


def create_app(
    agent_factory: Callable[[], GroundedAgent] | None = None,
    sqlite_path: str | None = None,
) -> FastAPI:
    app = FastAPI()
    app.state.sqlite_path = sqlite_path or load_config().sqlite_path
    app.state.agent_factory = agent_factory or _default_agent_factory(app.state.sqlite_path)

    @app.exception_handler(HTTPException)
    async def _http_exc(_: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.get("/api/v1/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/v1/chat", response_model=ChatResponse)
    def chat(request: ChatRequest):
        conversation_id = request.conversation_id or str(uuid.uuid4())
        initialize_database(app.state.sqlite_path)
        conversations = ConversationRepository(app.state.sqlite_path)
        users = UserRepository(app.state.sqlite_path)
        messages = __import__("smartassist_ai_support_agent.repositories.messages", fromlist=["MessageRepository"]).MessageRepository(app.state.sqlite_path)
        if request.conversation_id is None:
            user_id = _ensure_demo_user(users, app.state.sqlite_path)
            conversations.create_conversation(user_id, "SmartAssist chat")
        else:
            if conversations.get_conversation(conversation_id) is None:
                raise HTTPException(status_code=404, detail="conversation not found")
        history = messages.list_messages(conversation_id)[-6:]
        agent = app.state.agent_factory()
        user_msg = next((m.content for m in request.messages if m.role == "user"), None)
        if user_msg is None:
            raise HTTPException(status_code=422, detail="user message required")
        result = agent.answer(user_msg, ticket_intent=False, ticket_consent=False)
        messages.create_message(conversation_id, "user", user_msg, len(history) + 1)
        messages.create_message(conversation_id, "assistant", result.answer, len(history) + 2)
        return ChatResponse(answer=result.answer, citations=result.citations, ticket_id=result.ticket_id, escalation_requested=result.escalation_requested)

    return app


def _ensure_demo_user(users: UserRepository, sqlite_path: str) -> str:
    return users.create_user("Demo User", "demo@example.test")


def _default_agent_factory(sqlite_path: str):
    def factory() -> GroundedAgent:
        initialize_database(sqlite_path)
        retriever = KnowledgeRetriever(sqlite_path)
        ticket_repo = TicketRepository(sqlite_path)
        responses_client = FoundryModelClient(load_config())
        return GroundedAgent(responses_client=responses_client, retriever=retriever, ticket_service=ticket_repo, model=load_config().foundry_deployment_name)
    return factory
