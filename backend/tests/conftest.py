"""Shared test fixtures. Tests never call a real LLM or the internet."""

from collections.abc import Generator
from unittest import mock

import pytest
from pydantic import SecretStr

from app.core.config import settings
from tests.fixtures.fake_llm import FakeLLMClient


@pytest.fixture(scope="session", autouse=True)
def _no_real_llm_keys() -> Generator[None, None, None]:
    """Isolate tests from developer `.env` LLM keys so tests never hit live providers."""
    with (
        mock.patch.object(settings, "gemini_api_key", SecretStr("")),
        mock.patch.object(settings, "groq_api_key", SecretStr("")),
        mock.patch.object(settings, "local_server_api_key", SecretStr("")),
    ):
        yield


@pytest.fixture(scope="session", autouse=True)
def _no_network_access() -> Generator[None, None, None]:
    """m-T11: block real network access for the whole test session.

    Socket connects, DNS lookups and create_connection all raise, so a test
    that tries the live internet fails loudly instead of hanging or leaking.
    Offline fakes (httpx MockTransport, in-process TestClient, SQLite) do not
    open sockets and are unaffected.
    """
    import socket

    def _blocked(*args: object, **kwargs: object) -> None:
        raise RuntimeError("network access is disabled in tests; use MockTransport or fakes")

    with (
        mock.patch.object(socket.socket, "connect", _blocked),
        mock.patch.object(socket.socket, "connect_ex", _blocked),
        mock.patch("socket.create_connection", _blocked),
        mock.patch("socket.getaddrinfo", _blocked),
    ):
        yield


@pytest.fixture
def fake_llm() -> FakeLLMClient:
    """A fake LLM client that returns fixed text."""
    return FakeLLMClient()
