"""Общие фикстуры тестов."""

from __future__ import annotations

import time
from collections.abc import Callable

import pytest
from aiogram.types import Chat, Message, User


@pytest.fixture
def make_message() -> Callable[..., Message]:
    """Фабрика реальных объектов ``Message`` для прямых вызовов хендлеров."""

    def factory(text: str | None = "ping", chat_id: int = 42) -> Message:
        return Message(
            message_id=1,
            date=int(time.time()),
            chat=Chat(id=chat_id, type="private"),
            from_user=User(id=chat_id, is_bot=False, first_name="Tester"),
            text=text,
        )

    return factory


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Записывает тексты, отправленные хендлерами через ``Message.answer``.

    ``Message`` — frozen pydantic-модель, поэтому метод подменяется на классе,
    а не на экземпляре.
    """
    recorded: list[str] = []

    async def fake_answer(self: Message, text: str, **kwargs: object) -> None:
        recorded.append(text)

    monkeypatch.setattr(Message, "answer", fake_answer)
    return recorded
