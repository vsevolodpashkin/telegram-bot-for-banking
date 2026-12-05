"""Утилиты работы с текстом: нарезка длинных ответов под лимит Telegram."""

from __future__ import annotations

__all__ = ["TELEGRAM_MESSAGE_LIMIT", "split_message"]

TELEGRAM_MESSAGE_LIMIT = 4096
"""Максимальная длина одного сообщения Telegram (в символах UTF-16)."""


def split_message(text: str, limit: int = TELEGRAM_MESSAGE_LIMIT) -> list[str]:
    """Разбить текст на части не длиннее ``limit`` символов.

    Гарантии:
      * ``"".join(split_message(text, limit)) == text`` — символы не теряются
        и не добавляются, пробелы и переводы строк сохраняются как есть;
      * каждый элемент результата непустой и ``len(chunk) <= limit``;
      * разрез предпочитает границу строки, затем границу слова, и только
        при отсутствии подходящей позиции режет жёстко.

    Args:
        text: Исходный текст.
        limit: Максимальная длина одной части.

    Returns:
        Список частей. Пустой список для пустого текста.

    Raises:
        ValueError: если ``limit`` не положителен.
    """
    if limit <= 0:
        raise ValueError("limit должен быть больше нуля")
    if not text:
        return []
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    rest = text
    while len(rest) > limit:
        window = rest[:limit]

        cut = window.rfind("\n")
        if cut <= 0:
            cut = window.rfind(" ")
        if cut <= 0:
            # В окне нет ни перевода строки, ни пробела — режем жёстко.
            cut = limit
        else:
            # Разделитель остаётся в текущей части, чтобы ничего не потерять.
            cut += 1

        chunks.append(rest[:cut])
        rest = rest[cut:]

    if rest:
        chunks.append(rest)

    return chunks
