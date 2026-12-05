"""Unit-тесты нарезки длинных сообщений под лимит Telegram."""

from __future__ import annotations

import pytest

from bot.text import TELEGRAM_MESSAGE_LIMIT, split_message


def test_short_text_is_returned_as_single_chunk() -> None:
    assert split_message("привет") == ["привет"]


def test_text_at_exact_limit_is_not_split() -> None:
    text = "x" * TELEGRAM_MESSAGE_LIMIT

    assert split_message(text) == [text]


def test_empty_text_returns_empty_list() -> None:
    assert split_message("") == []


def test_long_text_is_split_without_losing_characters() -> None:
    text = "слово " * 5000

    chunks = split_message(text)

    assert len(chunks) > 1
    assert all(0 < len(chunk) <= TELEGRAM_MESSAGE_LIMIT for chunk in chunks)
    assert "".join(chunks) == text


def test_split_prefers_line_break() -> None:
    text = "a" * 10 + "\n" + "b" * 10

    chunks = split_message(text, limit=15)

    assert chunks[0] == "a" * 10 + "\n"
    assert "".join(chunks) == text


def test_split_prefers_word_boundary_when_no_line_break() -> None:
    text = "aaaa bbbb cccc"

    chunks = split_message(text, limit=10)

    assert chunks[0] == "aaaa bbbb "
    assert "".join(chunks) == text


def test_long_token_without_separators_is_hard_split() -> None:
    text = "x" * 25

    assert split_message(text, limit=10) == ["x" * 10, "x" * 10, "x" * 5]


def test_custom_limit_is_respected() -> None:
    assert split_message("abcdefghij", limit=4) == ["abcd", "efgh", "ij"]


@pytest.mark.parametrize("limit", [0, -1])
def test_non_positive_limit_raises(limit: int) -> None:
    with pytest.raises(ValueError):
        split_message("text", limit=limit)
