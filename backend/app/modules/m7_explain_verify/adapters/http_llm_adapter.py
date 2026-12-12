"""Shared behaviour of the real HTTP LLM adapters (Gemini, Groq).

A subclass only knows its provider's request shape and where the reply
text and token usage sit in the response. Timing, draft parsing,
per-attempt NFR-9 detail (tokens, latency, cost 0, shadow cost), and
failure recording live here so every provider behaves the same.
"""

import time
from decimal import Decimal

import httpx

from app.contracts.assistant import LlmCallRecord
from app.modules.m7_explain_verify.adapters.draft_parser import parse_draft_json
from app.modules.m7_explain_verify.adapters.llm_adapter import (
    LlmCallDetail,
    LlmDraft,
    LlmPrompt,
    LlmProviderError,
)
from app.modules.m7_explain_verify.adapters.prompt_builder import build_prompt_text
from app.modules.m7_explain_verify.adapters.provider_config import (
    LlmProviderSettings,
    LlmSettings,
    shadow_cost_usd,
)


class HttpLlmAdapter:
    """Base class for one real provider behind the `LlmAdapter` port."""

    def __init__(
        self,
        provider_settings: LlmProviderSettings,
        llm_settings: LlmSettings,
        api_key: str,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._provider_settings = provider_settings
        self._llm_settings = llm_settings
        self._api_key = api_key
        self._client = http_client if http_client is not None else httpx.Client()
        self._owns_client = http_client is None
        self.provider = provider_settings.provider
        self.model_name = provider_settings.model
        self.model_version = provider_settings.model
        self.last_call_details: list[LlmCallDetail] = []

    def _call_provider(self, prompt_text: str) -> tuple[str, int, int, str]:
        """Return (reply text, input tokens, output tokens, returned model)."""
        raise NotImplementedError

    def explain(self, prompt: LlmPrompt) -> LlmDraft:
        """Call the provider once; raise `LlmProviderError` on any failure."""
        started = time.perf_counter()
        try:
            text, input_tokens, output_tokens, returned_model = self._call_provider(
                build_prompt_text(prompt)
            )
            draft = parse_draft_json(text, self.provider)
        except LlmProviderError as exc:
            self.last_call_details = [self._detail(started, error=exc.reason)]
            raise
        if returned_model:
            self.model_version = returned_model
        self.last_call_details = [
            self._detail(started, input_tokens=input_tokens, output_tokens=output_tokens)
        ]
        return draft

    def _detail(
        self,
        started: float,
        *,
        input_tokens: int = 0,
        output_tokens: int = 0,
        error: str | None = None,
    ) -> LlmCallDetail:
        return LlmCallDetail(
            provider=self.provider,
            model_name=self.model_name,
            model_version=self.model_version,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=(time.perf_counter() - started) * 1000,
            shadow_cost_usd=shadow_cost_usd(self._provider_settings, input_tokens, output_tokens),
            shadow_price_version=self._llm_settings.shadow_price_version,
            error=error,
        )

    def describe_call(
        self, prompt: LlmPrompt, draft: LlmDraft, response_ms: float
    ) -> LlmCallRecord:
        """NFR-9 record: provider model, real tokens, free-tier cost 0."""
        detail = self.last_call_details[-1] if self.last_call_details else None
        return LlmCallRecord(
            model_name=self.model_name,
            model_version=self.model_version,
            tokens_used=detail.tokens_used if detail is not None else 0,
            response_ms=response_ms,
            estimated_cost=Decimal("0"),
        )

    def close(self) -> None:
        """Close the HTTP client when this adapter created it."""
        if self._owns_client:
            self._client.close()
