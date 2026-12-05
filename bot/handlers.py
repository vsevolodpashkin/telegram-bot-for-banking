"""Хендлеры Telegram: ``/start``, ``/help`` и пересылка текста ИИ-агенту.

Зависимость ``agent`` приходит из workflow-данных диспетчера (``dp["agent"]``),
поэтому хендлеры не создают HTTP-клиент сами и легко тестируются.
"""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from bot.agent_client import AgentClient, AgentResponseError, AgentUnavailableError
from bot.text import split_message

__all__ = [
    "router",
    "cmd_start",
    "cmd_help",
    "handle_text",
    "handle_unsupported",
]

logger = logging.getLogger(__name__)

router = Router(name="main")

START_TEXT = (
    "Привет! Я бот-посредник между Telegram и ИИ-агентом.\n\n"
    "Напишите мне любой вопрос текстом — я передам его агенту и верну ответ."
)

HELP_TEXT = (
    "Что я умею:\n"
    "• /start — приветствие\n"
    "• /help — эта справка\n\n"
    "Любое текстовое сообщение я пересылаю ИИ-агенту и возвращаю его ответ.\n"
    "Фото, видео, файлы и стикеры не поддерживаются."
)

UNSUPPORTED_TEXT = "Я понимаю только текстовые сообщения."
AGENT_UNAVAILABLE_TEXT = "Агент сейчас недоступен. Попробуйте чуть позже."
AGENT_BAD_RESPONSE_TEXT = "Агент вернул некорректный ответ. Попробуйте ещё раз."
INTERNAL_ERROR_TEXT = "Произошла непредвиденная ошибка. Попробуйте позже."


async def cmd_start(message: Message) -> None:
    """Ответить приветствием на ``/start``."""
    await message.answer(START_TEXT)


async def cmd_help(message: Message) -> None:
    """Ответить справкой на ``/help``."""
    await message.answer(HELP_TEXT)


async def handle_text(message: Message, agent: AgentClient) -> None:
    """Переслать текстовое сообщение агенту и вернуть его ответ.

    Ошибки агента переводятся в понятные пользователю сообщения; трейсбек
    пользователю никогда не отправляется.
    """
    text = message.text
    if not text:
        await message.answer(UNSUPPORTED_TEXT)
        return

    session_id = str(message.chat.id)
    logger.info("Пересылаю запрос агенту: chat_id=%s", session_id)

    try:
        reply = await agent.chat(text, session_id)
    except AgentUnavailableError:
        logger.warning("Агент недоступен: chat_id=%s", session_id)
        await message.answer(AGENT_UNAVAILABLE_TEXT)
        return
    except AgentResponseError:
        logger.warning("Агент вернул некорректный ответ: chat_id=%s", session_id)
        await message.answer(AGENT_BAD_RESPONSE_TEXT)
        return
    except Exception:
        # Граница приложения: не роняем polling из-за одной ошибки.
        logger.exception("Непредвиденная ошибка при обращении к агенту: chat_id=%s", session_id)
        await message.answer(INTERNAL_ERROR_TEXT)
        return

    for chunk in split_message(reply):
        await message.answer(chunk)


async def handle_unsupported(message: Message) -> None:
    """Ответить на нетекстовое сообщение (фото, стикер, файл и т.п.)."""
    await message.answer(UNSUPPORTED_TEXT)


# Порядок регистрации важен: наблюдатели проверяются сверху вниз, поэтому
# «catch-all» должен быть последним.
router.message.register(cmd_start, CommandStart())
router.message.register(cmd_help, Command("help"))
router.message.register(handle_text, F.text)
router.message.register(handle_unsupported)
