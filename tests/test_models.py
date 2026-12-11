from __future__ import annotations

from smartassist_ai_support_agent.models import (
    ChatMessage,
    ChatRequest,
    ChatResponse,
    Citation,
)


def test_model_exports_are_available():
    assert ChatMessage is not None
    assert ChatRequest is not None
    assert ChatResponse is not None
    assert Citation is not None
