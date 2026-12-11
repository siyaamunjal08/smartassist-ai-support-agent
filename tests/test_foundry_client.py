from __future__ import annotations

from dataclasses import dataclass

import pytest

from smartassist_ai_support_agent.config import AppConfig
from smartassist_ai_support_agent.foundry_client import FoundryModelClient


@dataclass
class FakeResponse:
    output_text: str | None = None
    output: list[object] | None = None


class FakeResponsesClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def responses(self):
        return self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


class FakeCredential:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeProjectClient:
    def __init__(self, responses_client):
        self.responses_client = responses_client
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True
        return False

    def get_openai_client(self):
        return self.responses_client


def test_generate_text_uses_configured_model(monkeypatch):
    response = FakeResponse(output_text="hello")
    responses_client = FakeResponsesClient(response)
    project_client = FakeProjectClient(responses_client)
    fake_credential = FakeCredential()
    monkeypatch.setattr(
        "smartassist_ai_support_agent.foundry_client.AIProjectClient",
        lambda **kwargs: project_client,
    )
    monkeypatch.setattr(
        "smartassist_ai_support_agent.foundry_client.DefaultAzureCredential",
        lambda: fake_credential,
    )

    client = FoundryModelClient(
        AppConfig(
            foundry_project_endpoint="https://example",
            foundry_deployment_name="deployment",
        )
    )
    result = client.generate_text("prompt")

    assert result.text == "hello"
    assert responses_client.calls[0]["model"] == "deployment"
    assert project_client.closed is True


def test_generate_text_rejects_empty_prompt():
    client = FoundryModelClient(
        AppConfig(
            foundry_project_endpoint="https://example",
            foundry_deployment_name="deployment",
        )
    )
    with pytest.raises(ValueError, match="must not be empty"):
        client.generate_text("   ")
