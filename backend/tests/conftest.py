"""Shared test fixtures. Tests never call a real LLM or the internet."""

import pytest

from tests.fixtures.fake_llm import FakeLLMClient


@pytest.fixture
def fake_llm() -> FakeLLMClient:
    """A fake LLM client that returns fixed text."""
    return FakeLLMClient()
