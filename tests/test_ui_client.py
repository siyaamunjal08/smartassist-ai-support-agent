from __future__ import annotations

from dataclasses import dataclass

import pytest

from smartassist_ai_support_agent.models import ChatMessage, ChatRequest
from smartassist_ai_support_agent.ui_client import ApiClient, ApiClientError


@dataclass
class FakeResponse:
    payload: object
    status_code: int = 200
    text: str = ""
    raise_error: bool = False

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload

    def raise_for_status(self):
        if self.raise_error:
            raise requests.HTTPError("bad")


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def request(self, method, url, timeout=None, **kwargs):
        self.calls.append((method, url, timeout, kwargs))
        return self.response


class BrokenSession:
    def request(self, *args, **kwargs):
        raise requests.Timeout("timeout secret")


import requests


def test_post_chat_uses_base_url_and_payload():
    session = FakeSession(FakeResponse({"answer": "ok"}))
    client = ApiClient("http://local", session=session)
    client.post_chat(ChatRequest(messages=[ChatMessage(role="user", content="Hi")]))
    method, url, timeout, kwargs = session.calls[0]
    assert method == "POST"
    assert url == "http://local/api/v1/chat"
    assert "messages" in kwargs["json"]


def test_ticket_lookup_encodes_identifier():
    session = FakeSession(FakeResponse({"ticket_id": "abc", "status": "open", "summary": "ok"}))
    client = ApiClient("http://local", session=session)
    client.get_ticket("a/b c")
    assert session.calls[0][1].endswith("/a%2Fb%20c")


def test_request_errors_are_sanitized():
    client = ApiClient("http://local", session=BrokenSession())
    with pytest.raises(ApiClientError, match="unavailable"):
        client.get_health()


def test_json_failures_are_sanitized():
    session = FakeSession(FakeResponse(ValueError("secret")))
    client = ApiClient("http://local", session=session)
    with pytest.raises(ApiClientError, match="unavailable"):
        client.get_health()


def test_non_object_json_is_rejected():
    session = FakeSession(FakeResponse([1, 2, 3]))
    client = ApiClient("http://local", session=session)
    with pytest.raises(ApiClientError, match="unavailable"):
        client.get_health()
