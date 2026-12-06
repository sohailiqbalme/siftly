"""Fake LLM client for tests. Returns fixed text. Never calls a real LLM.

Use this in tests instead of any real LLM client. A test that calls a real LLM
or the internet is a broken test.
"""


class FakeLLMClient:
    """A stand-in for the LLM. It always answers the same fixed text."""

    FIXED_ANSWER = "This is a fixed test answer. It states no numbers."

    def ask(self, question: str) -> str:
        """Return the fixed answer, whatever the question is."""
        return self.FIXED_ANSWER
