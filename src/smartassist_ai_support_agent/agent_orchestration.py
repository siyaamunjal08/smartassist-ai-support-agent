"""Grounded agent orchestration with a single search_knowledge tool."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol

from smartassist_ai_support_agent.models import (
    AgentGroundedResponse,
    Citation,
    SearchKnowledgePassage,
    SearchKnowledgeRequest,
    SearchKnowledgeResponse,
)

_MAX_TOOL_CALLS = 3


class KnowledgeRetrieverProtocol(Protocol):
    def search(self, question: str, limit: int = 3) -> Any: ...


class FoundryResponsesProtocol(Protocol):
    def create(self, **kwargs: Any) -> Any: ...


@dataclass(frozen=True)
class GroundedAgent:
    responses_client: FoundryResponsesProtocol
    retriever: KnowledgeRetrieverProtocol
    model: str

    def answer(self, question: str) -> AgentGroundedResponse:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ]
        citations: list[Citation] = []
        tool_calls: list[dict[str, Any]] = []
        for _ in range(_MAX_TOOL_CALLS):
            response = self.responses_client.create(
                model=self.model,
                input=messages,
                tools=[_SEARCH_KNOWLEDGE_TOOL],
            )
            output = list(getattr(response, "output", []) or [])
            function_calls = [item for item in output if getattr(item, "type", None) == "function_call"]
            if not function_calls:
                answer = _extract_text(response)
                if citations:
                    return AgentGroundedResponse(answer=answer, citations=citations, tool_calls=tool_calls)
                if not answer:
                    answer = "I’m not able to answer that confidently from the available knowledge."
                return AgentGroundedResponse(answer=answer, citations=citations, tool_calls=tool_calls, abstained=not citations)

            for call in function_calls:
                name = getattr(call, "name", None)
                call_id = getattr(call, "call_id", None) or getattr(call, "id", None)
                arguments = _parse_arguments(getattr(call, "arguments", "{}"))
                if name != "search_knowledge":
                    return AgentGroundedResponse(
                        answer="I can only use the supported knowledge search tool.",
                        citations=[],
                        tool_calls=tool_calls,
                        abstained=True,
                    )
                request = SearchKnowledgeRequest.model_validate(arguments)
                search_result = self.retriever.search(request.question)
                passages = getattr(search_result, "passages", []) or []
                reason = getattr(search_result, "reason", None)
                if not passages:
                    messages.append({
                        "type": "function_call_output",
                        "call_id": call_id,
                        "output": json.dumps({"passages": [], "reason": reason or "No indexed support document matched the question."}),
                    })
                    tool_calls.append({"name": name, "arguments": arguments, "result": []})
                    continue
                payload = SearchKnowledgeResponse(passages=passages, reason=None).model_dump()
                messages.append({"type": "function_call_output", "call_id": call_id, "output": json.dumps(payload)})
                tool_calls.append({"name": name, "arguments": arguments, "result": payload["passages"]})
                citations = [
                    Citation(source_id=passage.source_path, title=passage.title, snippet=passage.passage)
                    for passage in passages
                ]
        return AgentGroundedResponse(
            answer="I’m not able to answer that confidently from the available knowledge.",
            citations=citations,
            tool_calls=tool_calls,
            abstained=True,
        )


def _parse_arguments(arguments: Any) -> dict[str, Any]:
    if isinstance(arguments, dict):
        return arguments
    if not isinstance(arguments, str):
        raise ValueError("Tool arguments must be valid JSON.")
    try:
        parsed = json.loads(arguments or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError("Tool arguments must be valid JSON.") from exc
    if not isinstance(parsed, dict):
        raise ValueError("Tool arguments must be a JSON object.")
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
    "You are a grounded SmartAssist agent. Use only the search_knowledge tool when needed. "
    "If no evidence is returned, ask a clarifying question or say you cannot answer confidently. "
    "Cite retrieved passages with title, source_path, and section metadata."
)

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
