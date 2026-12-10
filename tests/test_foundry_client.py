from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

import pytest

from smartassist_ai_support_agent.config import AppConfig
from smartassist_ai_support_agent.foundry_client import (
    FoundryConfigurationError,
    FoundryModelClient,
)


@pytest.fixture()
def app_config() -> AppConfig:
    return AppConfig(
        foundry_project_endpoint="https://example.test",
        foundry_deployment_name="deployment-a",
        sqlite_path="./data/app.db",
    )


@patch("smartassist_ai_support_agent.foundry_client.DefaultAzureCredential")
@patch("smartassist_ai_support_agent.foundry_client.AIProjectClient")
def test_generate_text_uses_deployment_and_prompt_and_cleans_up(
    mock_project_client: MagicMock,
    mock_credential: MagicMock,
    app_config: AppConfig,
) -> None:
    credential_instance = mock_credential.return_value
    credential_instance.__enter__.return_value = credential_instance

    client_instance = mock_project_client.return_value
    client_instance.__enter__.return_value = client_instance
    responses = client_instance.get_openai_client.return_value.responses
    responses.create.return_value = SimpleNamespace(output_text="Hello from Foundry")

    audit = MagicMock()
    audit.attach_mock(mock_credential, "credential_factory")
    audit.attach_mock(credential_instance, "credential")
    audit.attach_mock(mock_project_client, "project_factory")
    audit.attach_mock(client_instance, "project")
    audit.attach_mock(client_instance.get_openai_client, "get_openai_client")
    audit.attach_mock(responses.create, "create")

    result = FoundryModelClient(app_config).generate_text("How can I help?")

    assert result.text == "Hello from Foundry"
    mock_project_client.assert_called_once_with(
        endpoint=app_config.foundry_project_endpoint,
        credential=credential_instance,
    )
    assert audit.mock_calls == [
        call.credential_factory(),
        call.credential.__enter__(),
        call.project_factory(
            endpoint=app_config.foundry_project_endpoint,
            credential=credential_instance,
        ),
        call.project.__enter__(),
        call.project.get_openai_client(),
        call.create(model=app_config.foundry_deployment_name, input="How can I help?"),
        call.project.__exit__(None, None, None),
        call.credential.__exit__(None, None, None),
    ]


@pytest.mark.parametrize(
    "response,expected",
    [
        (SimpleNamespace(output_text="Direct text"), "Direct text"),
        (
            SimpleNamespace(
                output=[
                    SimpleNamespace(
                        content=[
                            SimpleNamespace(text="Part one"),
                            SimpleNamespace(text="Part two"),
                        ]
                    )
                ]
            ),
            "Part one\nPart two",
        ),
    ],
)
def test_extract_text_handles_output_shapes(response: object, expected: str) -> None:
    assert FoundryModelClient._extract_text(response) == expected


@patch("smartassist_ai_support_agent.foundry_client.DefaultAzureCredential")
def test_generate_text_rejects_blank_prompt(
    mock_credential: MagicMock, app_config: AppConfig
) -> None:
    mock_credential.return_value = MagicMock()

    client = FoundryModelClient(app_config)

    with pytest.raises(ValueError, match="prompt must not be empty"):
        client.generate_text("   ")


@patch("smartassist_ai_support_agent.foundry_client.DefaultAzureCredential")
@patch("smartassist_ai_support_agent.foundry_client.AIProjectClient")
def test_generate_text_rejects_empty_model_response(
    mock_project_client: MagicMock,
    mock_credential: MagicMock,
    app_config: AppConfig,
) -> None:
    credential_instance = mock_credential.return_value
    credential_instance.__enter__.return_value = credential_instance

    client_instance = mock_project_client.return_value
    client_instance.__enter__.return_value = client_instance
    client_instance.get_openai_client.return_value.responses.create.return_value = (
        SimpleNamespace(output_text="")
    )

    with pytest.raises(RuntimeError, match="returned no text response"):
        FoundryModelClient(app_config).generate_text("Hello")

    assert client_instance.__exit__.call_count == 1
    assert credential_instance.__exit__.call_count == 1


@patch("smartassist_ai_support_agent.foundry_client.DefaultAzureCredential")
@patch("smartassist_ai_support_agent.foundry_client.AIProjectClient")
def test_generate_text_sanitizes_service_errors(
    mock_project_client: MagicMock,
    mock_credential: MagicMock,
    app_config: AppConfig,
) -> None:
    credential_instance = mock_credential.return_value
    credential_instance.__enter__.return_value = credential_instance

    client_instance = mock_project_client.return_value
    client_instance.__enter__.return_value = client_instance
    client_instance.get_openai_client.return_value.responses.create.side_effect = (
        Exception("billing token leaked")
    )

    with pytest.raises(RuntimeError, match="could not be reached or used"):
        FoundryModelClient(app_config).generate_text("Hello")

    assert client_instance.__exit__.call_count == 1
    assert credential_instance.__exit__.call_count == 1


@patch("smartassist_ai_support_agent.foundry_client.DefaultAzureCredential")
@patch("smartassist_ai_support_agent.foundry_client.AIProjectClient")
def test_generate_text_sanitizes_runtime_errors(
    mock_project_client: MagicMock,
    mock_credential: MagicMock,
    app_config: AppConfig,
) -> None:
    credential_instance = mock_credential.return_value
    credential_instance.__enter__.return_value = credential_instance

    client_instance = mock_project_client.return_value
    client_instance.__enter__.return_value = client_instance
    client_instance.get_openai_client.return_value.responses.create.side_effect = (
        RuntimeError("service unavailable")
    )

    with pytest.raises(RuntimeError, match="could not be reached or used"):
        FoundryModelClient(app_config).generate_text("Hello")

    assert client_instance.__exit__.call_count == 1
    assert credential_instance.__exit__.call_count == 1


@patch("smartassist_ai_support_agent.foundry_client.DefaultAzureCredential")
@patch("smartassist_ai_support_agent.foundry_client.AIProjectClient")
def test_project_client_initialization_error_is_sanitized(
    mock_project_client: MagicMock,
    mock_credential: MagicMock,
    app_config: AppConfig,
) -> None:
    mock_credential.return_value = MagicMock()
    mock_project_client.side_effect = Exception("role assignment failed")

    with pytest.raises(RuntimeError, match="could not be reached or used"):
        FoundryModelClient(app_config).generate_text("Hello")
