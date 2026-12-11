from __future__ import annotations

from dataclasses import dataclass

import pytest
import requests

from smartassist_ai_support_agent.models import ChatMessage, ChatRequest
from smartassist_ai_support_agent.ui_client import ApiClient, ApiClientError


@dataclass
class FakeHttpErrorResponse:
    status_code: int
    text: str = ""


@dataclass
class FakeResponse:
    payload: object
    status_code: int = 200
    text: str = ""
    raise_http_error: bool = False

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload

    def raise_for_status(self):
        if self.raise_http_error:
            error = requests.HTTPError(f"{self.status_code} error")
            error.response = FakeHttpErrorResponse(self.status_code, self.text)
            raise error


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


def test_post_chat_uses_base_url_and_payload():
    session = FakeSession(FakeResponse({"answer": "ok"}))
    client = ApiClient("http://local", session=session)
    client.post_chat(ChatRequest(messages=[ChatMessage(role="user", content="Hi")]))
    method, url, _timeout, kwargs = session.calls[0]
    assert method == "POST"
    assert url == "http://local/api/v1/chat"
    assert "messages" in kwargs["json"]


def test_ticket_lookup_encodes_identifier():
    session = FakeSession(
        FakeResponse({"ticket_id": "abc", "status": "open", "summary": "ok"})
    )
    client = ApiClient("http://local", session=session)
    client.get_ticket("a/b c")
    assert session.calls[0][1].endswith("/a%2Fb%20c")


def test_ticket_lookup_404_preserves_only_status_code():
    session = FakeSession(
        FakeResponse(
            {"detail": "missing secret"},
            status_code=404,
            text="missing secret",
            raise_http_error=True,
        )
    )
    client = ApiClient("http://local", session=session)
    with pytest.raises(ApiClientError) as excinfo:
        client.get_ticket("missing")
    assert excinfo.value.status_code == 404
    assert "secret" not in excinfo.value.message.lower()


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


def test_http_500_body_is_sanitized():
    session = FakeSession(
        FakeResponse(
            {"detail": "secret body"},
            status_code=500,
            text="secret body",
            raise_http_error=True,
        )
    )
    client = ApiClient("http://local", session=session)
    with pytest.raises(ApiClientError) as excinfo:
        client.get_health()
    assert excinfo.value.status_code == 500
    assert "secret" not in excinfo.value.message.lower()


def test_timeout_text_is_sanitized():
    client = ApiClient("http://local", session=BrokenSession())
    with pytest.raises(ApiClientError) as excinfo:
        client.post_chat(ChatRequest(messages=[ChatMessage(role="user", content="Hi")]))
    assert "timeout secret" not in excinfo.value.message.lower()
