"""Azure AI Foundry model adapter for SmartAssist."""

from __future__ import annotations

from dataclasses import dataclass

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

from smartassist_ai_support_agent.config import AppConfig


class FoundryConfigurationError(RuntimeError):
    """Raised when the Foundry client cannot be created or used safely."""


@dataclass(frozen=True)
class FoundryResponse:
    """Application-level response from the Foundry model adapter."""

    text: str


class FoundryModelClient:
    """Minimal backend adapter for the Azure AI Foundry Responses API."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def _project_client(self) -> AIProjectClient:
        try:
            with DefaultAzureCredential() as credential:
                return AIProjectClient(
                    endpoint=self._config.foundry_project_endpoint,
                    credential=credential,
                )
        except Exception as exc:  # pragma: no cover - SDK-specific failures
            raise FoundryConfigurationError(
                "Unable to initialize the Azure AI Foundry client. "
                "Check the project endpoint, sign-in, and role access."
            ) from exc

    def generate_text(self, prompt: str) -> FoundryResponse:
        if not prompt.strip():
            raise ValueError("prompt must not be empty")

        try:
            with self._project_client() as client:
                responses_client = client.get_openai_client()
                response = responses_client.responses.create(
                    model=self._config.foundry_deployment_name,
                    input=prompt,
                )
        except FoundryConfigurationError:
            raise
        except Exception as exc:  # pragma: no cover - SDK/network failures
            raise RuntimeError(
                "The configured Foundry deployment could not be reached or used."
            ) from exc

        text = self._extract_text(response)
        if not text:
            raise RuntimeError("The Foundry deployment returned no text response.")
        return FoundryResponse(text=text)

    @staticmethod
    def _extract_text(response: object) -> str:
        output = getattr(response, "output_text", None)
        if isinstance(output, str):
            return output.strip()

        output_items = getattr(response, "output", None) or []
        parts: list[str] = []
        for item in output_items:
            content = getattr(item, "content", None) or []
            for part in content:
                text = getattr(part, "text", None)
                if isinstance(text, str) and text.strip():
                    parts.append(text.strip())
        return "\n".join(parts).strip()
