from __future__ import annotations

from dataclasses import dataclass

import pytest

from smartassist_ai_support_agent.models import ChatMessage, ChatRequest
from smartassist_ai_support_agent.ui_client import ApiClient, ApiClientError


@dataclass
class FakeResponse:
    payload: dict
    status_code: int = 200
    raise_error: bool = False

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.raise_error:
            raise Exception("bad")


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def request(self, method, url, timeout=None, **kwargs):
        self.calls.append((method, url, timeout, kwargs))
        return self.response


def test_post_chat_uses_base_url_and_payload():
    session = FakeSession(FakeResponse({"answer": "ok"}))
    client = ApiClient("http://local", session=session)
    client.post_chat(ChatRequest(messages=[ChatMessage(role="user", content="Hi")]))
    assert session.calls[0][1] == "http://local/api/v1/chat"


def test_request_errors_are_sanitized():
    class BrokenSession:
        def request(self, *args, **kwargs):
            raise Exception("secret")
    client = ApiClient("http://local", session=BrokenSession())
    with pytest.raises(ApiClientError, match="unavailable"):
        client.get_health()
