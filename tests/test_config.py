from __future__ import annotations

import pytest

from smartassist_ai_support_agent.config import ConfigurationError, load_config


def test_load_config_requires_foundry_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FOUNDRY_PROJECT_ENDPOINT", raising=False)
    monkeypatch.delenv("FOUNDRY_DEPLOYMENT_NAME", raising=False)

    with pytest.raises(ConfigurationError, match="FOUNDRY_PROJECT_ENDPOINT"):
        load_config()


def test_load_config_rejects_placeholder_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "   ")
    monkeypatch.setenv("FOUNDRY_DEPLOYMENT_NAME", "deployment-a")

    with pytest.raises(ConfigurationError, match="FOUNDRY_PROJECT_ENDPOINT"):
        load_config()


def test_load_config_returns_trimmed_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", " https://example.test ")
    monkeypatch.setenv("FOUNDRY_DEPLOYMENT_NAME", " deployment-a ")
    monkeypatch.setenv("SMARTASSIST_SQLITE_PATH", " ./data/app.db ")

    config = load_config()

    assert config.foundry_project_endpoint == "https://example.test"
    assert config.foundry_deployment_name == "deployment-a"
    assert config.sqlite_path == "./data/app.db"
