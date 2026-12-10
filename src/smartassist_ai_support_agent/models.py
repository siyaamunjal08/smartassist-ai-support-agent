"""Shared request and response models for SmartAssist AI."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    messages: list[ChatMessage] = Field(min_length=1)
    ticket_intent: bool = False
    ticket_consent: bool = False


class Citation(BaseModel):
    source_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    snippet: str = Field(min_length=1)


class SearchKnowledgeRequest(BaseModel):
    question: str = Field(min_length=1, max_length=512)


class SearchKnowledgePassage(BaseModel):
    title: str = Field(min_length=1)
    source_path: str = Field(min_length=1)
    section: str = Field(min_length=1)
    passage: str = Field(min_length=1)


class SearchKnowledgeResponse(BaseModel):
    passages: list[SearchKnowledgePassage] = Field(default_factory=list)
    reason: Optional[str] = None


class TicketCreateRequest(BaseModel):
    subject: str = Field(min_length=1)
    description: str = Field(min_length=1)
    category: str = Field(default="other", min_length=1)
    demo_user_id: Optional[str] = None
    conversation_id: Optional[str] = None


class TicketToolRequest(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=1000)
    category: str = Field(default="other", min_length=1)
    demo_user_id: Optional[str] = None
    conversation_id: Optional[str] = None
    consent: bool = Field(default=False)


class TicketStatusRequest(BaseModel):
    ticket_id: str = Field(min_length=1)


class TicketStatusResponse(BaseModel):
    ticket_id: str = Field(min_length=1)
    status: Literal["open", "in_progress", "resolved", "closed"]


class TicketStatusSummary(BaseModel):
    ticket_id: str = Field(min_length=1)
    status: Literal["open", "in_progress", "resolved", "closed"]
    summary: str = Field(min_length=1)


class EscalationRequest(BaseModel):
    conversation_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class EscalationRecord(BaseModel):
    escalation_id: str = Field(min_length=1)
    conversation_id: str = Field(min_length=1)
    ticket_id: Optional[str] = None
    reason: str = Field(min_length=1)
    status: str = Field(min_length=1)
    created_at: str = Field(min_length=1)


class AgentGroundedResponse(BaseModel):
    answer: str = Field(min_length=1)
    citations: list[Citation] = Field(default_factory=list)
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    abstained: bool = False
    ticket_id: Optional[str] = None
    escalation_requested: bool = False
    escalation_id: Optional[str] = None
    escalation_status: Optional[str] = None


class ChatResponse(BaseModel):
    conversation_id: Optional[str] = None
    answer: str = Field(min_length=1)
    citations: list[Citation] = Field(default_factory=list)
    ticket_id: Optional[str] = None
    escalation_requested: bool = False
    escalation_id: Optional[str] = None
    escalation_status: Optional[str] = None
