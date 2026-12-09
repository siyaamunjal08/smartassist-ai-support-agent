"""Application configuration helpers."""

from __future__ import annotations

from dataclasses import dataclass
import os


class ConfigurationError(RuntimeError):
    """Raised when required application configuration is missing."""


@dataclass(frozen=True)
class AppConfig:
    foundry_project_endpoint: str
    foundry_deployment_name: str
    sqlite_path: str = "./data/smartassist.db"


def load_config() -> AppConfig:
    endpoint = os.getenv("FOUNDRY_PROJECT_ENDPOINT", "").strip()
    deployment = os.getenv("FOUNDRY_DEPLOYMENT_NAME", "").strip()
    sqlite_path = os.getenv("SMARTASSIST_SQLITE_PATH", "./data/smartassist.db").strip()

    missing = [
        name
        for name, value in (
            ("FOUNDRY_PROJECT_ENDPOINT", endpoint),
            ("FOUNDRY_DEPLOYMENT_NAME", deployment),
        )
        if not value
    ]
    if missing:
        raise ConfigurationError(
            "Missing required configuration: " + ", ".join(missing)
        )

    return AppConfig(
        foundry_project_endpoint=endpoint,
        foundry_deployment_name=deployment,
        sqlite_path=sqlite_path,
    )
