"""HTTP client helpers for the Streamlit support UI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests

from smartassist_ai_support_agent.models import ChatRequest


@dataclass(frozen=True)
class ApiClientError(RuntimeError):
    message: str


@dataclass(frozen=True)
class ApiClient:
    base_url: str
    timeout_seconds: float = 10.0
    session: requests.Session | None = None

    def post_chat(self, payload: ChatRequest) -> dict[str, Any]:
        response = self._request("POST", "/api/v1/chat", json=payload.model_dump())
        return response.json()

    def get_ticket(self, ticket_id: str) -> dict[str, Any]:
        response = self._request("GET", f"/api/v1/tickets/{ticket_id}")
        return response.json()

    def get_health(self) -> dict[str, Any]:
        response = self._request("GET", "/api/v1/health")
        return response.json()

    def _request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        try:
            response = (self.session or requests).request(method, self._url(path), timeout=self.timeout_seconds, **kwargs)
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            raise ApiClientError("SmartAssist backend is unavailable.") from exc

    def _url(self, path: str) -> str:
        return f"{self.base_url.rstrip('/')}{path}"
