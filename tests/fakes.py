"""Заглушки для тестов: клиент агента и сессия Telegram."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import GetMe
from aiogram.types import BotFullInfo

__all__ = ["BOT_INFO", "FakeAgent", "RecordingSession"]

BOT_INFO = BotFullInfo(
    id=42,
    is_bot=True,
    first_name="TestBot",
    can_join_groups=True,
    can_read_all_group_messages=False,
    supports_guest_queries=False,
    supports_inline_queries=False,
    needs_inline_query_location=False,
    can_connect_to_business=False,
    has_main_web_app=False,
    has_topics_enabled=False,
    allows_users_to_create_topics=False,
    has_topic_sidebar=False,
    can_manage_bots=False,
    supports_join_request_queries=False,
)


class FakeAgent:
    """Заглушка ``AgentClient``: возвращает заданный ответ или бросает ошибку."""

    def __init__(self, reply: str = "ok", error: BaseException | None = None) -> None:
        self._reply = reply
        self._error = error
        self.calls: list[tuple[str, str]] = []

    async def chat(self, message: str, session_id: str) -> str:
        self.calls.append((message, session_id))
        if self._error is not None:
            raise self._error
        return self._reply


class RecordingSession(BaseSession):
    """Сессия Telegram, которая записывает исходящие методы вместо обращения к сети."""

    def __init__(self) -> None:
        super().__init__()
        self.sent: list[Any] = []

    async def close(self) -> None:
        return None

    async def make_request(
        self,
        bot: Bot,
        method: Any,
        timeout: int | None = None,
    ) -> Any:
        if isinstance(method, GetMe):
            return BOT_INFO
        self.sent.append(method)
        return True

    async def stream_content(
        self,
        url: str,
        headers: dict[str, Any] | None = None,
        timeout: int = 30,
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ) -> AsyncGenerator[bytes, None]:
        yield b""
