"""Unit-тесты хендлеров: прямые вызовы, без сети и без Telegram."""

from __future__ import annotations

from collections.abc import Callable

from aiogram.types import Message

from bot.agent_client import AgentResponseError, AgentUnavailableError
from bot.handlers import (
    AGENT_BAD_RESPONSE_TEXT,
    AGENT_UNAVAILABLE_TEXT,
    HELP_TEXT,
    INTERNAL_ERROR_TEXT,
    START_TEXT,
    UNSUPPORTED_TEXT,
    cmd_help,
    cmd_start,
    handle_text,
    handle_unsupported,
)
from bot.text import TELEGRAM_MESSAGE_LIMIT
from tests.fakes import FakeAgent


async def test_start_answers_greeting(
    make_message: Callable[..., Message],
    sent: list[str],
) -> None:
    await cmd_start(make_message("/start"))

    assert sent == [START_TEXT]


async def test_help_answers_help(
    make_message: Callable[..., Message],
    sent: list[str],
) -> None:
    await cmd_help(make_message("/help"))

    assert sent == [HELP_TEXT]


async def test_text_is_forwarded_with_chat_id_as_session(
    make_message: Callable[..., Message],
    sent: list[str],
) -> None:
    agent = FakeAgent(reply="pong")

    await handle_text(make_message("привет", chat_id=777), agent=agent)

    assert agent.calls == [("привет", "777")]
    assert sent == ["pong"]


async def test_long_reply_is_split_into_several_messages(
    make_message: Callable[..., Message],
    sent: list[str],
) -> None:
    reply = "x" * (TELEGRAM_MESSAGE_LIMIT * 2 + 10)
    agent = FakeAgent(reply=reply)

    await handle_text(make_message("привет"), agent=agent)

    assert len(sent) == 3
    assert all(len(chunk) <= TELEGRAM_MESSAGE_LIMIT for chunk in sent)
    assert "".join(sent) == reply


async def test_unavailable_agent_is_reported_to_user(
    make_message: Callable[..., Message],
    sent: list[str],
) -> None:
    agent = FakeAgent(error=AgentUnavailableError("down"))

    await handle_text(make_message("привет"), agent=agent)

    assert sent == [AGENT_UNAVAILABLE_TEXT]


async def test_bad_agent_response_is_reported_to_user(
    make_message: Callable[..., Message],
    sent: list[str],
) -> None:
    agent = FakeAgent(error=AgentResponseError("bad"))

    await handle_text(make_message("привет"), agent=agent)

    assert sent == [AGENT_BAD_RESPONSE_TEXT]


async def test_unexpected_error_is_reported_without_leaking_details(
    make_message: Callable[..., Message],
    sent: list[str],
) -> None:
    agent = FakeAgent(error=RuntimeError("boom"))

    await handle_text(make_message("привет"), agent=agent)

    assert sent == [INTERNAL_ERROR_TEXT]
    assert all("boom" not in chunk for chunk in sent)


async def test_message_without_text_is_treated_as_unsupported(
    make_message: Callable[..., Message],
    sent: list[str],
) -> None:
    agent = FakeAgent()

    await handle_text(make_message(None), agent=agent)

    assert agent.calls == []
    assert sent == [UNSUPPORTED_TEXT]


async def test_unsupported_message_answers(
    make_message: Callable[..., Message],
    sent: list[str],
) -> None:
    await handle_unsupported(make_message(None))

    assert sent == [UNSUPPORTED_TEXT]
