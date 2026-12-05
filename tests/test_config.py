"""Unit-тесты конфигурации: дефолты, обязательность токена, сборка URL, секреты."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from bot.config import Settings, get_settings

_ENV_NAMES = (
    "BOT_TOKEN",
    "AGENT_BASE_URL",
    "AGENT_CHAT_PATH",
    "AGENT_TIMEOUT",
    "AGENT_API_TOKEN",
    "LOG_LEVEL",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Изолируем тесты от переменных окружения и кэша настроек."""
    for name in _ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()


def test_defaults_are_applied() -> None:
    settings = Settings(bot_token="123:ABC", _env_file=None)

    assert settings.agent_base_url == "http://localhost:8080"
    assert settings.agent_chat_path == "/api/v1/chat"
    assert settings.agent_timeout == 30.0
    assert settings.agent_api_token is None
    assert settings.log_level == "INFO"


def test_bot_token_is_required() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_values_are_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", "999:XYZ")
    monkeypatch.setenv("AGENT_BASE_URL", "http://192.168.1.10:9000")
    monkeypatch.setenv("AGENT_CHAT_PATH", "/api/v1/chat")
    monkeypatch.setenv("AGENT_TIMEOUT", "5.5")
    monkeypatch.setenv("AGENT_API_TOKEN", "agent-secret")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    settings = Settings(_env_file=None)

    assert settings.bot_token.get_secret_value() == "999:XYZ"
    assert settings.agent_base_url == "http://192.168.1.10:9000"
    assert settings.agent_timeout == 5.5
    assert settings.agent_api_token is not None
    assert settings.agent_api_token.get_secret_value() == "agent-secret"
    assert settings.log_level == "DEBUG"


@pytest.mark.parametrize(
    ("base_url", "path", "expected"),
    [
        ("http://host:8080", "/api/v1/chat", "http://host:8080/api/v1/chat"),
        ("http://host:8080/", "/api/v1/chat", "http://host:8080/api/v1/chat"),
        ("http://host:8080/", "api/v1/chat", "http://host:8080/api/v1/chat"),
        ("http://host:8080", "api/v1/chat", "http://host:8080/api/v1/chat"),
    ],
)
def test_agent_chat_url_has_no_double_slashes(
    base_url: str,
    path: str,
    expected: str,
) -> None:
    settings = Settings(
        bot_token="123:ABC",
        agent_base_url=base_url,
        agent_chat_path=path,
        _env_file=None,
    )

    assert settings.agent_chat_url == expected


@pytest.mark.parametrize("timeout", [0, -1.0])
def test_timeout_must_be_positive(timeout: float) -> None:
    with pytest.raises(ValidationError):
        Settings(bot_token="123:ABC", agent_timeout=timeout, _env_file=None)


def test_secrets_are_not_exposed_in_repr() -> None:
    settings = Settings(
        bot_token="123:SUPER-SECRET",
        agent_api_token="agent-secret",
        _env_file=None,
    )

    rendered = repr(settings)

    assert "123:SUPER-SECRET" not in rendered
    assert "agent-secret" not in rendered


def test_get_settings_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", "111:AAA")

    first = get_settings()
    second = get_settings()

    assert first is second
