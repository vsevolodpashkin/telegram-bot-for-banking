"""Конфигурация бота: загрузка настроек из окружения и файла ``.env``."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

__all__ = ["Settings", "get_settings"]


class Settings(BaseSettings):
    """Настройки приложения.

    Имена полей читаются из переменных окружения без учёта регистра:
    ``bot_token`` ← ``BOT_TOKEN``, ``agent_base_url`` ← ``AGENT_BASE_URL`` и т.д.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: SecretStr
    """Токен Telegram-бота от @BotFather. Обязательный, без значения по умолчанию."""

    agent_base_url: str = "http://localhost:8080"
    """Базовый URL ИИ-агента в локальной сети (без пути эндпоинта)."""

    agent_chat_path: str = "/api/v1/chat"
    """Путь единственного используемого эндпоинта агента."""

    agent_timeout: float = Field(default=30.0, gt=0)
    """Таймаут HTTP-запроса к агенту в секундах."""

    agent_api_token: SecretStr | None = None
    """Опциональный Bearer-токен для агента. ``None`` — заголовок не отправляется."""

    log_level: str = "INFO"
    """Уровень логирования (``DEBUG``/``INFO``/``WARNING``/...)."""

    @property
    def agent_chat_url(self) -> str:
        """Полный URL эндпоинта чата без дублирующихся слэшей."""
        return f"{self.agent_base_url.rstrip('/')}/{self.agent_chat_path.lstrip('/')}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Вернуть единственный экземпляр настроек.

    Кэш сбрасывается через ``get_settings.cache_clear()`` — это нужно тестам,
    которые подменяют переменные окружения.
    """
    return Settings()
