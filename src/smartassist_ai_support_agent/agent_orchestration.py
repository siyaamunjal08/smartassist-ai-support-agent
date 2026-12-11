"""Grounded agent orchestration with ticket, escalation, and knowledge tools."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import uuid4

from smartassist_ai_support_agent.models import (
    AgentGroundedResponse,
    Citation,
    EscalationRecord,
    SearchKnowledgeRequest,
    SearchKnowledgeResponse,
    TicketStatusRequest,
    TicketToolRequest,
)

_MAX_TOOL_CALLS = 4


class KnowledgeRetrieverProtocol(Protocol):
    def search(self, question: str, limit: int = 3) -> Any: ...


class FoundryResponsesProtocol(Protocol):
    def create(self, **kwargs: Any) -> Any: ...


class TicketServiceProtocol(Protocol):
    def create_ticket(self, **kwargs: Any) -> str: ...

    def get_ticket_status_summary(self, ticket_id: str) -> dict[str, str]: ...


class EscalationQueueProtocol(Protocol):
    def record_escalation(self, **kwargs: Any) -> Any: ...


@dataclass(frozen=True)
class GroundedAgent:
    responses_client: FoundryResponsesProtocol
    retriever: KnowledgeRetrieverProtocol
    ticket_service: TicketServiceProtocol | None = None
    escalation_queue: EscalationQueueProtocol | None = None
    model: str = ""

    def answer(
        self,
        question: str,
        ticket_intent: bool = False,
        ticket_consent: bool = False,
        history: list[dict[str, Any]] | None = None,
        *,
        conversation_id: str | None = None,
        demo_user_id: str | None = None,
    ) -> AgentGroundedResponse:
        return self._run(
            question,
            ticket_intent=ticket_intent,
            ticket_consent=ticket_consent,
            history=history or [],
            conversation_id=conversation_id,
            demo_user_id=demo_user_id,
        )

    def _run(
        self,
        question: str,
        ticket_intent: bool,
        ticket_consent: bool,
        history: list[dict[str, Any]],
        conversation_id: str | None,
        demo_user_id: str | None,
    ) -> AgentGroundedResponse:
        messages: list[dict[str, Any]] = [
            {
                "type": "message",
                "role": "system",
                "content": _SYSTEM_PROMPT
                + (
                    " The user has selected ticket creation and consented in the UI. "
                    "Once the issue is clear, create the ticket without asking for IDs or consent again."
                    if ticket_intent and ticket_consent
                    else ""
                ),
            },
            *[{"type": "message", **message} for message in history],
            {"type": "message", "role": "user", "content": question},
        ]
        citations: list[Citation] = []
        tool_calls: list[dict[str, Any]] = []
        ticket_id: str | None = None
        escalation_requested = False
        for _ in range(_MAX_TOOL_CALLS):
            response = self.responses_client.create(
                model=self.model, input=messages, tools=_allowed_tools()
            )
            output = list(getattr(response, "output", []) or [])
            function_calls = [
                item
                for item in output
                if getattr(item, "type", None) == "function_call"
            ]
            if not function_calls:
                answer = _extract_text(response)
                if not citations and not answer:
                    answer = "I’m not able to answer that confidently from the available knowledge."
                return AgentGroundedResponse(
                    answer=answer,
                    citations=citations,
                    tool_calls=tool_calls,
                    abstained=not citations,
                    ticket_id=ticket_id,
                    escalation_requested=escalation_requested,
                )

            for call in function_calls:
                name = getattr(call, "name", None)
                call_id = getattr(call, "call_id", None) or getattr(call, "id", None)
                arguments = _parse_arguments(getattr(call, "arguments", "{}"))
                if name not in _ALLOWED_TOOL_NAMES:
                    return AgentGroundedResponse(
                        answer="I can only use the supported SmartAssist tools.",
                        citations=[],
                        tool_calls=tool_calls,
                        abstained=True,
                    )
                if name == "search_knowledge":
                    request = SearchKnowledgeRequest.model_validate(arguments)
                    search_result = self.retriever.search(request.question)
                    passages = getattr(search_result, "passages", []) or []
                    reason = getattr(search_result, "reason", None)
                    if not passages:
                        messages.append(
                            _function_call_output(
                                call_id,
                                {
                                    "passages": [],
                                    "reason": reason
                                    or "No indexed support document matched the question.",
                                },
                            )
                        )
                        tool_calls.append(
                            {"name": name, "arguments": arguments, "result": []}
                        )
                        continue
                    payload = SearchKnowledgeResponse(
                        passages=passages, reason=None
                    ).model_dump()
                    messages.append(_function_call_output(call_id, payload))
                    citations = [
                        Citation(
                            source_id=p.source_path, title=p.title, snippet=p.passage
                        )
                        for p in passages
                    ]
                    tool_calls.append(
                        {
                            "name": name,
                            "arguments": arguments,
                            "result": payload["passages"],
                        }
                    )
                    continue
                if name == "create_ticket":
                    if not (ticket_intent and ticket_consent):
                        return AgentGroundedResponse(
                            answer="I can help create a ticket only after you confirm you want me to do that.",
                            citations=citations,
                            tool_calls=tool_calls,
                            abstained=True,
                            ticket_id=ticket_id,
                        )
                    request = TicketToolRequest.model_validate(arguments)
                    ticket_id = self.ticket_service.create_ticket(
                        subject=request.subject,
                        description=request.description,
                        category=request.category,
                        demo_user_id=demo_user_id,
                        conversation_id=conversation_id,
                    )
                    messages.append(
                        _function_call_output(
                            call_id, {"ticket_id": ticket_id, "status": "open"}
                        )
                    )
                    tool_calls.append(
                        {"name": name, "arguments": arguments, "ticket_id": ticket_id}
                    )
                    return AgentGroundedResponse(
                        answer=f"Ticket {ticket_id} has been created and is currently open.",
                        citations=citations,
                        tool_calls=tool_calls,
                        abstained=False,
                        ticket_id=ticket_id,
                        escalation_requested=escalation_requested,
                    )
                if name == "get_ticket_status":
                    request = TicketStatusRequest.model_validate(arguments)
                    summary = self.ticket_service.get_ticket_status_summary(
                        request.ticket_id
                    )
                    messages.append(_function_call_output(call_id, summary))
                    tool_calls.append(
                        {"name": name, "arguments": arguments, "result": summary}
                    )
                    continue
                if name == "escalate_to_human":
                    escalation_requested = True
                    record = self._record_escalation(
                        arguments,
                        ticket_id=ticket_id,
                        reason_hint="human help requested",
                    )
                    messages.append(_function_call_output(call_id, record))
                    tool_calls.append(
                        {"name": name, "arguments": arguments, "result": record}
                    )
                    continue
        return AgentGroundedResponse(
            answer="I’m not able to answer that confidently from the available knowledge.",
            citations=citations,
            tool_calls=tool_calls,
            abstained=True,
            ticket_id=ticket_id,
            escalation_requested=escalation_requested,
        )

    def _record_escalation(
        self, arguments: dict[str, Any], ticket_id: str | None, reason_hint: str
    ) -> dict[str, Any]:
        if self.escalation_queue is None:
            record = EscalationRecord(
                escalation_id=str(uuid4()),
                conversation_id=arguments.get("conversation_id", "unknown"),
                ticket_id=ticket_id,
                reason=arguments.get("reason", reason_hint),
                status="pending_review",
                created_at=datetime.now(UTC).isoformat(),
            )
            return record.model_dump()
        return _serialize_record(
            self.escalation_queue.record_escalation(
                conversation_id=arguments.get("conversation_id"),
                ticket_id=ticket_id,
                reason=arguments.get("reason", reason_hint),
            )
        )


def _serialize_record(record: Any) -> dict[str, Any]:
    if hasattr(record, "model_dump"):
        return record.model_dump()
    if isinstance(record, dict):
        return record
    return {
        key: getattr(record, key)
        for key in (
            "escalation_id",
            "conversation_id",
            "ticket_id",
            "reason",
            "status",
            "created_at",
        )
        if hasattr(record, key)
    }


def _allowed_tools() -> list[dict[str, Any]]:
    return [
        _SEARCH_KNOWLEDGE_TOOL,
        _CREATE_TICKET_TOOL,
        _GET_TICKET_STATUS_TOOL,
        _ESCALATE_TO_HUMAN_TOOL,
    ]


def _function_call_output(call_id: Any, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "function_call_output",
        "call_id": call_id,
        "output": json.dumps(payload),
    }


def _parse_arguments(arguments: Any) -> dict[str, Any]:
    if isinstance(arguments, dict):
        return arguments
    if not isinstance(arguments, str):
        raise TypeError("Tool arguments must be valid JSON.")
    try:
        parsed = json.loads(arguments or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError("Tool arguments must be valid JSON.") from exc
    if not isinstance(parsed, dict):
        raise TypeError("Tool arguments must be a JSON object.")
    return parsed


def _extract_text(response: Any) -> str:
    text = getattr(response, "output_text", None)
    if isinstance(text, str):
        return text.strip()
    parts: list[str] = []
    for item in getattr(response, "output", []) or []:
        content = getattr(item, "content", None) or []
        for part in content:
            candidate = getattr(part, "text", None)
            if isinstance(candidate, str) and candidate.strip():
                parts.append(candidate.strip())
    return "\n".join(parts).strip()


_SYSTEM_PROMPT = (
    "You are a grounded SmartAssist agent. Use only the registered tools when needed. "
    "If no evidence is returned, ask a clarifying question or say you cannot answer confidently. "
    "Never claim a human has been contacted; say the case is pending human review instead."
)

_ALLOWED_TOOL_NAMES = {
    "search_knowledge",
    "create_ticket",
    "get_ticket_status",
    "escalate_to_human",
}

_SEARCH_KNOWLEDGE_TOOL = {
    "type": "function",
    "name": "search_knowledge",
    "description": "Search the indexed support knowledge for a customer question.",
    "parameters": {
        "type": "object",
        "properties": {
            "question": {"type": "string", "minLength": 1, "maxLength": 512}
        },
        "required": ["question"],
        "additionalProperties": False,
    },
}
_CREATE_TICKET_TOOL = {
    "type": "function",
    "name": "create_ticket",
    "description": "Create a support ticket with a subject and description after consent. "
    "Order numbers, email addresses, and account IDs are optional and should not be requested.",
    "parameters": {
        "type": "object",
        "properties": {
            "subject": {"type": "string", "minLength": 1, "maxLength": 200},
            "description": {"type": "string", "minLength": 1, "maxLength": 1000},
            "category": {
                "type": "string",
                "enum": ["technical", "billing", "account", "other"],
            },
            "consent": {"type": "boolean"},
        },
        "required": ["subject", "description", "consent"],
        "additionalProperties": False,
    },
}
_GET_TICKET_STATUS_TOOL = {
    "type": "function",
    "name": "get_ticket_status",
    "description": "Look up a ticket using the repository's customer-safe status summary.",
    "parameters": {
        "type": "object",
        "properties": {"ticket_id": {"type": "string", "minLength": 1}},
        "required": ["ticket_id"],
        "additionalProperties": False,
    },
}
_ESCALATE_TO_HUMAN_TOOL = {
    "type": "function",
    "name": "escalate_to_human",
    "description": "Queue a local escalation record for pending human review.",
    "parameters": {
        "type": "object",
        "properties": {
            "conversation_id": {"type": "string", "minLength": 1},
            "ticket_id": {"type": "string"},
            "reason": {"type": "string", "minLength": 1, "maxLength": 500},
            "trigger": {
                "type": "string",
                "enum": ["explicit_request", "unresolved_case", "missing_evidence"],
            },
        },
        "required": ["conversation_id", "reason", "trigger"],
        "additionalProperties": False,
    },
}
