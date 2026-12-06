"""The fake LLM fixture returns fixed text and never calls the internet."""

import pytest

from tests.fixtures.fake_llm import FakeLLMClient

pytestmark = pytest.mark.unit


def test_fake_llm_returns_fixed_text(fake_llm: FakeLLMClient) -> None:
    """The fake LLM answers the same fixed text for any question."""
    assert fake_llm.ask("What is the revenue?") == FakeLLMClient.FIXED_ANSWER
    assert fake_llm.ask("Anything else?") == FakeLLMClient.FIXED_ANSWER
