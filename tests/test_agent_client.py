"""Unit-тесты HTTP-клиента агента: контракт запроса/ответа и маппинг ошибок."""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest

from bot.agent_client import (
    AgentResponseError,
    AgentUnavailableError,
    ChatRequest,
    ChatResponse,
    HttpAgentClient,
)

BASE_URL = "http://agent.test:8080"
CHAT_PATH = "/api/v1/chat"
FULL_URL = "http://agent.test:8080/api/v1/chat"

RequestHandler = Callable[[httpx.Request], httpx.Response]


def _client_with(handler: RequestHandler) -> httpx.AsyncClient:
    """Асинхронный клиент без сети: ответы отдаёт ``handler``."""
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _ok(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"reply": "pong"})


def test_chat_request_serializes_only_contract_fields() -> None:
    assert ChatRequest(message="m", session_id="s").model_dump() == {
        "message": "m",
        "session_id": "s",
    }


def test_chat_response_requires_reply_field() -> None:
    assert ChatResponse(reply="x").reply == "x"


async def test_chat_sends_contract_payload_and_returns_reply() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"reply": "pong"})

    async with _client_with(handler) as client:
        agent = HttpAgentClient(BASE_URL, CHAT_PATH, client=client)
        reply = await agent.chat("привет", "42")

    assert reply == "pong"
    assert len(captured) == 1
    request = captured[0]
    assert request.method == "POST"
    assert str(request.url) == FULL_URL
    assert json.loads(request.content) == {"message": "привет", "session_id": "42"}


async def test_server_error_maps_to_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"detail": "down"})

    async with _client_with(handler) as client:
        agent = HttpAgentClient(BASE_URL, CHAT_PATH, client=client)
        with pytest.raises(AgentUnavailableError) as exc_info:
            await agent.chat("hi", "1")

    assert "503" in str(exc_info.value)


async def test_client_error_maps_to_response_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "not found"})

    async with _client_with(handler) as client:
        agent = HttpAgentClient(BASE_URL, CHAT_PATH, client=client)
        with pytest.raises(AgentResponseError) as exc_info:
            await agent.chat("hi", "1")

    assert "404" in str(exc_info.value)


async def test_non_json_body_maps_to_response_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not json at all")

    async with _client_with(handler) as client:
        agent = HttpAgentClient(BASE_URL, CHAT_PATH, client=client)
        with pytest.raises(AgentResponseError):
            await agent.chat("hi", "1")


async def test_schema_mismatch_maps_to_response_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"answer": "wrong field"})

    async with _client_with(handler) as client:
        agent = HttpAgentClient(BASE_URL, CHAT_PATH, client=client)
        with pytest.raises(AgentResponseError):
            await agent.chat("hi", "1")


async def test_timeout_maps_to_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow")

    async with _client_with(handler) as client:
        agent = HttpAgentClient(BASE_URL, CHAT_PATH, client=client)
        with pytest.raises(AgentUnavailableError) as exc_info:
            await agent.chat("hi", "1")

    assert exc_info.value.__cause__ is not None


async def test_connect_error_maps_to_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    async with _client_with(handler) as client:
        agent = HttpAgentClient(BASE_URL, CHAT_PATH, client=client)
        with pytest.raises(AgentUnavailableError) as exc_info:
            await agent.chat("hi", "1")

    assert exc_info.value.__cause__ is not None


async def test_authorization_header_is_sent_when_token_given() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"reply": "pong"})

    async with _client_with(handler) as client:
        agent = HttpAgentClient(BASE_URL, CHAT_PATH, token="secret-token", client=client)
        await agent.chat("hi", "1")

    assert captured[0].headers.get("authorization") == "Bearer secret-token"


async def test_no_authorization_header_without_token() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"reply": "pong"})

    async with _client_with(handler) as client:
        agent = HttpAgentClient(BASE_URL, CHAT_PATH, client=client)
        await agent.chat("hi", "1")

    assert "authorization" not in captured[0].headers


async def test_injected_client_is_not_closed_by_aclose() -> None:
    async with _client_with(_ok) as client:
        agent = HttpAgentClient(BASE_URL, CHAT_PATH, client=client)
        await agent.aclose()

        assert not client.is_closed
        assert await agent.chat("hi", "1") == "pong"


async def test_owned_client_aclose_is_idempotent() -> None:
    agent = HttpAgentClient(BASE_URL, CHAT_PATH, timeout=1.0)

    await agent.aclose()
    await agent.aclose()

    assert agent.url == FULL_URL


@pytest.mark.parametrize(
    ("base_url", "path", "expected"),
    [
        ("http://host:8080", "/api/v1/chat", "http://host:8080/api/v1/chat"),
        ("http://host:8080/", "/api/v1/chat", "http://host:8080/api/v1/chat"),
        ("http://host:8080/", "api/v1/chat", "http://host:8080/api/v1/chat"),
    ],
)
def test_url_is_joined_without_double_slashes(
    base_url: str,
    path: str,
    expected: str,
) -> None:
    agent = HttpAgentClient(base_url, path)

    assert agent.url == expected
