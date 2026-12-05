"""Интеграционные тесты: реальный HTTP-сервер агента + реальный клиент + реальный роутер.

Сеть Telegram не используется: исходящие методы бота перехватывает
``RecordingSession``, а агент поднимается как настоящий HTTP-сервер на
случайном локальном порту.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.test import detach_router
from aiogram.types import Message

from bot.agent_client import HttpAgentClient
from bot.handlers import (
    AGENT_BAD_RESPONSE_TEXT,
    AGENT_UNAVAILABLE_TEXT,
    START_TEXT,
    handle_text,
    router,
)
from tests.fakes import RecordingSession


class FakeAgentServer:
    """Минимальный сервер, повторяющий контракт ``POST /api/v1/chat``."""

    def __init__(self) -> None:
        self.received: list[dict[str, Any]] = []
        self.status = 200
        self.reply = "pong"
        self.raw_body: str | None = None
        self.base_url = ""

    async def handle_chat(self, request: web.Request) -> web.Response:
        self.received.append(await request.json())
        if self.raw_body is not None:
            return web.Response(
                status=self.status,
                text=self.raw_body,
                content_type="text/plain",
            )
        if self.status >= 400:
            return web.Response(status=self.status, text="error")
        return web.json_response({"reply": self.reply})


@pytest.fixture
async def fake_agent() -> AsyncIterator[FakeAgentServer]:
    """Поднимает фейкового агента на свободном локальном порту."""
    server = FakeAgentServer()
    app = web.Application()
    app.router.add_post("/api/v1/chat", server.handle_chat)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    host, port = runner.addresses[0]
    server.base_url = f"http://{host}:{port}"

    try:
        yield server
    finally:
        await runner.cleanup()


@pytest.fixture
async def agent_client(fake_agent: FakeAgentServer) -> AsyncIterator[HttpAgentClient]:
    """Настоящий ``HttpAgentClient``, направленный на фейкового агента."""
    client = HttpAgentClient(base_url=fake_agent.base_url, timeout=5.0)
    try:
        yield client
    finally:
        await client.aclose()


@pytest.fixture
async def dispatcher(
    agent_client: HttpAgentClient,
) -> AsyncIterator[tuple[Dispatcher, Bot, RecordingSession]]:
    """Настоящий ``Dispatcher`` с боевым роутером и записью исходящих методов."""
    session = RecordingSession()
    bot = Bot("42:TEST", session=session)
    dp = Dispatcher()
    # Роутер можно подключить к диспетчеру только один раз за процесс,
    # поэтому перед каждым подключением отцепляем его от предыдущего родителя.
    dp.include_router(detach_router(router))
    dp["agent"] = agent_client

    try:
        yield dp, bot, session
    finally:
        await bot.session.close()


def _update(text: str, chat_id: int = 42) -> dict[str, Any]:
    """Сырой Telegram-апдейт с текстовым сообщением."""
    return {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "date": 1700000000,
            "chat": {"id": chat_id, "type": "private"},
            "from": {"id": chat_id, "is_bot": False, "first_name": "Tester"},
            "text": text,
        },
    }


async def test_handler_forwards_message_and_returns_agent_reply(
    fake_agent: FakeAgentServer,
    agent_client: HttpAgentClient,
    make_message: Callable[..., Message],
    sent: list[str],
) -> None:
    """Сквозной путь: хендлер → HTTP-клиент → настоящий сервер агента."""
    fake_agent.reply = "Ответ агента"

    await handle_text(make_message("привет", chat_id=777), agent=agent_client)

    assert fake_agent.received == [{"message": "привет", "session_id": "777"}]
    assert sent == ["Ответ агента"]


async def test_router_sends_text_to_agent_and_answers_user(
    dispatcher: tuple[Dispatcher, Bot, RecordingSession],
    fake_agent: FakeAgentServer,
) -> None:
    """Полная маршрутизация aiogram: фильтры, DI агента, реальный HTTP."""
    dp, bot, session = dispatcher
    fake_agent.reply = "pong"

    await dp.feed_raw_update(bot, _update("привет"))

    assert fake_agent.received == [{"message": "привет", "session_id": "42"}]
    assert [method.text for method in session.sent] == ["pong"]


async def test_router_handles_start_without_calling_agent(
    dispatcher: tuple[Dispatcher, Bot, RecordingSession],
    fake_agent: FakeAgentServer,
) -> None:
    dp, bot, session = dispatcher

    await dp.feed_raw_update(bot, _update("/start"))

    assert fake_agent.received == []
    assert [method.text for method in session.sent] == [START_TEXT]


async def test_agent_5xx_is_reported_to_user(
    dispatcher: tuple[Dispatcher, Bot, RecordingSession],
    fake_agent: FakeAgentServer,
) -> None:
    dp, bot, session = dispatcher
    fake_agent.status = 503

    await dp.feed_raw_update(bot, _update("привет"))

    assert [method.text for method in session.sent] == [AGENT_UNAVAILABLE_TEXT]


async def test_non_json_agent_body_is_reported_to_user(
    dispatcher: tuple[Dispatcher, Bot, RecordingSession],
    fake_agent: FakeAgentServer,
) -> None:
    dp, bot, session = dispatcher
    fake_agent.raw_body = "<html>not json</html>"

    await dp.feed_raw_update(bot, _update("привет"))

    assert [method.text for method in session.sent] == [AGENT_BAD_RESPONSE_TEXT]
