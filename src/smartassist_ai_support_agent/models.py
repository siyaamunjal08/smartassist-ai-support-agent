"""Shared request and response models for SmartAssist AI."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    messages: list[ChatMessage] = Field(min_length=1)


class Citation(BaseModel):
    source_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    snippet: str = Field(min_length=1)


class TicketCreateRequest(BaseModel):
    subject: str = Field(min_length=1)
    description: str = Field(min_length=1)
    category: str = Field(default="other", min_length=1)
    demo_user_id: Optional[str] = None
    conversation_id: Optional[str] = None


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


class ChatResponse(BaseModel):
    answer: str = Field(min_length=1)
    citations: list[Citation] = Field(default_factory=list)
    ticket_id: Optional[str] = None
    escalation_requested: bool = False
