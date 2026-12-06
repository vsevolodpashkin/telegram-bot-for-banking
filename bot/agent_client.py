"""HTTP-клиент ИИ-агента.

Контракт (зафиксирован и не меняется):
    запрос  ``POST {"message": str, "session_id": str}``
    ответ   ``{"reply": str}``

Все сетевые и контрактные сбои приводятся к трём типизированным исключениям,
чтобы хендлеры не знали про httpx.
"""

from __future__ import annotations

import logging
from typing import Protocol

import httpx
from pydantic import BaseModel, ValidationError, Field

__all__ = [
    "AgentClient",
    "AgentError",
    "AgentResponseError",
    "AgentUnavailableError",
    "ChatRequest",
    "ChatResponse",
    "HttpAgentClient",
]

logger = logging.getLogger(__name__)


class AgentError(Exception):
    """Базовая ошибка обращения к ИИ-агенту."""


class AgentUnavailableError(AgentError):
    """Агент недоступен: таймаут, обрыв соединения, ответ 5xx."""


class AgentResponseError(AgentError):
    """Агент ответил, но ответ непригоден: 4xx, не-JSON, нарушение схемы."""


class ChatRequest(BaseModel):
    """Тело запроса к ``POST /api/v1/chat``."""

    message: str = Field(min_length=1, description="Сообщение пользователя агента")
    session_id: str


class ChatResponse(BaseModel):
    """Тело ответа агента."""
    
    answer: str
    steps: int = Field(description="Число шагов работы агента")


class AgentClient(Protocol):
    """Протокол клиента агента — позволяет подменять транспорт в тестах."""

    async def chat(self, message: str, session_id: str) -> str:
        """Отправить сообщение агенту и вернуть текст ответа."""
        ...


def _join_url(base_url: str, path: str) -> str:
    """Склеить базовый URL и путь без дублирующихся слэшей."""
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


class HttpAgentClient:
    """Клиент агента поверх ``httpx.AsyncClient``."""

    def __init__(
        self,
        base_url: str,
        chat_path: str = "/v1/chat",
        timeout: float = 30.0,
        token: str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        """Создать клиент.

        Args:
            base_url: Базовый URL агента, например ``http://192.168.1.10:8080``.
            chat_path: Путь эндпоинта чата.
            timeout: Таймаут запроса в секундах (для внутреннего клиента).
            token: Опциональный Bearer-токен; ``None`` — без заголовка авторизации.
            client: Готовый ``httpx.AsyncClient`` для тестов. Если передан, он
                используется как есть и **не** закрывается в :meth:`aclose`.
        """
        self._url = _join_url(base_url, chat_path)
        self._headers: dict[str, str] = {}
        if token:
            self._headers["Authorization"] = f"Bearer {token}"

        if client is None:
            self._client = httpx.AsyncClient(timeout=timeout)
            self._owns_client = True
        else:
            self._client = client
            self._owns_client = False

    @property
    def url(self) -> str:
        """Полный URL эндпоинта чата."""
        return self._url

    async def chat(self, message: str, session_id: str) -> str:
        """Отправить сообщение агенту и вернуть текст ответа.

        Raises:
            AgentUnavailableError: таймаут, сетевой сбой или HTTP 5xx.
            AgentResponseError: HTTP 4xx, не-JSON тело или нарушение схемы.
        """
        payload = ChatRequest(message=message, session_id=session_id).model_dump()

        try:
            response = await self._client.post(
                self._url,
                json=payload,
                headers=self._headers,
            )
        except httpx.TimeoutException as exc:
            raise AgentUnavailableError(
                f"Агент не ответил за отведённое время ({self._url})"
            ) from exc
        except httpx.TransportError as exc:
            raise AgentUnavailableError(
                f"Не удалось соединиться с агентом ({self._url})"
            ) from exc

        logger.debug("POST %s -> HTTP %s", self._url, response.status_code)

        if response.status_code >= 500:
            raise AgentUnavailableError(
                f"Агент вернул ошибку сервера: HTTP {response.status_code}"
            )
        if response.status_code >= 400:
            raise AgentResponseError(
                f"Агент отклонил запрос: HTTP {response.status_code}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise AgentResponseError("Агент вернул тело, которое не является JSON") from exc

        try:
            parsed = ChatResponse.model_validate(data)
        except ValidationError as exc:
            raise AgentResponseError(
                "Ответ агента не соответствует контракту {'reply': str}"
            ) from exc

        return parsed.answer

    async def aclose(self) -> None:
        """Закрыть внутренний HTTP-клиент. Идемпотентно.

        Внешний (инъецированный) клиент не закрывается — им владеет вызывающий код.
        """
        if self._owns_client and not self._client.is_closed:
            await self._client.aclose()

    async def __aenter__(self) -> HttpAgentClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()
