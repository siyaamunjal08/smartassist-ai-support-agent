"""HTTP client helpers for the Streamlit support UI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import requests

from smartassist_ai_support_agent.models import ChatRequest


@dataclass(frozen=True)
class ApiClientError(RuntimeError):
    message: str
    status_code: int | None = None


@dataclass(frozen=True)
class ApiClient:
    base_url: str
    timeout_seconds: float = 10.0
    session: requests.Session | None = None

    def post_chat(self, payload: ChatRequest) -> dict[str, Any]:
        return self._request_json(
            "POST",
            "/api/v1/chat",
            json=payload.model_dump(),
            timeout=(self.timeout_seconds, 90),
        )

    def get_ticket(self, ticket_id: str) -> dict[str, Any]:
        return self._request_json("GET", f"/api/v1/tickets/{quote(ticket_id, safe='')}")

    def get_health(self) -> dict[str, Any]:
        return self._request_json("GET", "/api/v1/health")

    def _request_json(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = self._request(method, path, **kwargs)
            payload = response.json()
            if not isinstance(payload, dict):
                raise TypeError("JSON response must be an object")
            return payload
        except requests.HTTPError as exc:
            status = getattr(exc.response, "status_code", None)
            message = "SmartAssist backend is unavailable."
            if status == 404:
                message = "Not found."
            raise ApiClientError(message, status_code=status) from exc
        except (requests.RequestException, TypeError, ValueError) as exc:
            raise ApiClientError("SmartAssist backend is unavailable.") from exc

    def _request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        try:
            response = (self.session or requests).request(
                method,
                self._url(path),
                timeout=kwargs.pop("timeout", self.timeout_seconds),
                **kwargs,
            )
            response.raise_for_status()
            return response
        except requests.HTTPError:
            raise
        except requests.RequestException as exc:
            raise ApiClientError("SmartAssist backend is unavailable.") from exc

    def _url(self, path: str) -> str:
        return f"{self.base_url.rstrip('/')}{path}"
