"""Точка входа: сборка диспетчера и запуск long polling."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from aiogram import Bot, Dispatcher

from bot.agent_client import HttpAgentClient
from bot.config import get_settings
from bot.handlers import router

__all__ = ["configure_logging", "main"]

logger = logging.getLogger(__name__)


def configure_logging(level: str) -> None:
    """Настроить корневое логирование."""
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )


async def _close_all(closers: list[tuple[str, Callable[[], Awaitable[None]]]]) -> None:
    """Закрыть ресурсы, не давая сбою одного закрытия пропустить остальные."""
    for name, closer in closers:
        try:
            await closer()
        except Exception:
            logger.exception("Не удалось закрыть ресурс: %s", name)


async def main() -> None:
    """Запустить бота: читает настройки, поднимает polling, закрывает ресурсы."""
    settings = get_settings()
    configure_logging(settings.log_level)

    agent = HttpAgentClient(
        base_url=settings.agent_base_url,
        chat_path=settings.agent_chat_path,
        timeout=settings.agent_timeout,
        token=(
            settings.agent_api_token.get_secret_value()
            if settings.agent_api_token is not None
            else None
        ),
    )
    bot = Bot(token=settings.bot_token.get_secret_value())

    dp = Dispatcher()
    dp.include_router(router)
    dp["agent"] = agent

    logger.info("Запускаю polling, эндпоинт агента: %s", settings.agent_chat_url)
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await _close_all(
            [
                ("HTTP-клиент агента", agent.aclose),
                ("сессия Telegram-бота", bot.session.close),
            ]
        )


if __name__ == "__main__":
    asyncio.run(main())
