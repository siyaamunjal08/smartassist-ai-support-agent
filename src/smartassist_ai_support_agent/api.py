from __future__ import annotations

from typing import Callable
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from smartassist_ai_support_agent.agent_orchestration import GroundedAgent
from smartassist_ai_support_agent.config import load_config
from smartassist_ai_support_agent.foundry_client import FoundryModelClient
from smartassist_ai_support_agent.knowledge_index import KnowledgeRetriever
from smartassist_ai_support_agent.models import ChatRequest, ChatResponse, TicketStatusSummary
from smartassist_ai_support_agent.repositories import ConversationRepository, TicketRepository, UserRepository
from smartassist_ai_support_agent.repositories.escalations import EscalationQueueRepository
from smartassist_ai_support_agent.repositories.messages import MessageRepository
from smartassist_ai_support_agent.storage import initialize_database


def create_app(agent_factory: Callable[[], GroundedAgent] | None = None, sqlite_path: str | None = None) -> FastAPI:
    app = FastAPI()
    app.state.sqlite_path = sqlite_path or load_config().sqlite_path
    app.state.agent_factory = agent_factory or _default_agent_factory(app.state.sqlite_path)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, __: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": "Invalid request body."})

    @app.exception_handler(HTTPException)
    async def _http_exc(_: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(RuntimeError)
    async def _runtime_error(_: Request, __: RuntimeError):
        return JSONResponse(status_code=503, content={"detail": "The service is temporarily unavailable."})

    @app.get("/api/v1/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/v1/chat", response_model=ChatResponse)
    def chat(request: ChatRequest):
        initialize_database(app.state.sqlite_path)
        conversations = ConversationRepository(app.state.sqlite_path)
        users = UserRepository(app.state.sqlite_path)
        messages = MessageRepository(app.state.sqlite_path)
        escalation_queue = EscalationQueueRepository(app.state.sqlite_path)

        if request.conversation_id is None:
            user_id = _ensure_demo_user(users)
            conversation_id = conversations.create_conversation(user_id, "SmartAssist chat")
        else:
            conversation_id = request.conversation_id
            if conversations.get_conversation(conversation_id) is None:
                raise HTTPException(status_code=404, detail="conversation not found")

        history = [
            {"role": row["role"], "content": row["content"]}
            for row in messages.list_messages(conversation_id)[-6:]
            if row["role"] in {"user", "assistant"}
        ]
        user_msg = next((m.content for m in request.messages if m.role == "user"), None)
        if user_msg is None:
            raise HTTPException(status_code=422, detail="user message required")

        agent = app.state.agent_factory()
        result = agent.answer(
            user_msg,
            ticket_intent=request.ticket_intent,
            ticket_consent=request.ticket_consent,
            history=history,
        )
        sequence_number = (messages.list_messages(conversation_id)[-1]["sequence_number"] if messages.list_messages(conversation_id) else 0) + 1
        messages.create_message(conversation_id, "user", user_msg, sequence_number)
        messages.create_message(conversation_id, "assistant", result.answer, sequence_number + 1)
        if result.escalation_requested:
            record = escalation_queue.record_escalation(conversation_id=conversation_id, ticket_id=result.ticket_id, reason="pending human review")
            return ChatResponse(conversation_id=conversation_id, answer=result.answer, citations=result.citations, ticket_id=result.ticket_id, escalation_requested=True)
        return ChatResponse(conversation_id=conversation_id, answer=result.answer, citations=result.citations, ticket_id=result.ticket_id, escalation_requested=result.escalation_requested)

    @app.get("/api/v1/tickets/{ticket_id}", response_model=TicketStatusSummary)
    def get_ticket(ticket_id: str) -> TicketStatusSummary:
        ticket = TicketRepository(app.state.sqlite_path).get_ticket_status_summary(ticket_id)
        return TicketStatusSummary.model_validate(ticket)

    return app


def _ensure_demo_user(users: UserRepository) -> str:
    try:
        return users.create_user("Demo User", "demo@example.test")
    except Exception:
        with users.connection() as connection:
            row = connection.execute("SELECT id FROM demo_users WHERE email = ?", ("demo@example.test",)).fetchone()
            if row:
                return row["id"]
        raise


def _default_agent_factory(sqlite_path: str):
    def factory() -> GroundedAgent:
        initialize_database(sqlite_path)
        retriever = KnowledgeRetriever(sqlite_path)
        ticket_repo = TicketRepository(sqlite_path)
        escalation_queue = EscalationQueueRepository(sqlite_path)
        responses_client = FoundryModelClient(load_config())
        return GroundedAgent(responses_client=responses_client, retriever=retriever, ticket_service=ticket_repo, escalation_queue=escalation_queue, model=load_config().foundry_deployment_name)

    return factory
