"""Failover across LLM providers: primary first, then backup (FR-24).

Any provider failure — 429, 5xx, timeout, network, schema-invalid
reply — moves to the next provider inside the config time budget. A
per-provider circuit breaker skips a repeatedly failing provider for
its cooldown. When every provider fails or is skipped, this raises
`LlmProviderError` and the caller shows the deterministic fallback;
unverified text is never shown. Every attempt (including skipped
ones) is recorded in `last_call_details` for the NFR-9 log.
"""

import time
from collections.abc import Callable
from decimal import Decimal

from app.contracts.assistant import LlmCallRecord
from app.modules.m7_explain_verify.adapters.circuit_breaker import CircuitBreaker
from app.modules.m7_explain_verify.adapters.llm_adapter import (
    LlmAdapter,
    LlmCallDetail,
    LlmDraft,
    LlmPrompt,
    LlmProviderError,
)
from app.modules.m7_explain_verify.adapters.provider_config import LlmSettings


def _provider_name(adapter: LlmAdapter) -> str:
    """The adapter's provider name, falling back to its model name."""
    provider = getattr(adapter, "provider", None)
    return provider if isinstance(provider, str) and provider else adapter.model_name


def _attempt_details(adapter: LlmAdapter) -> list[LlmCallDetail]:
    """The adapter's recorded attempts for its last call, if it has any."""
    details = getattr(adapter, "last_call_details", None)
    if isinstance(details, list):
        return [detail for detail in details if isinstance(detail, LlmCallDetail)]
    return []


class FailoverLlmAdapter:
    """Try each provider in order until one answers or all have failed."""

    def __init__(
        self,
        adapters: list[LlmAdapter],
        llm_settings: LlmSettings,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not adapters:
            raise ValueError("FailoverLlmAdapter needs at least one adapter")
        self._adapters = list(adapters)
        self._budget_seconds = llm_settings.total_budget_seconds
        self._clock = clock
        self._breakers = {
            _provider_name(adapter): CircuitBreaker(
                llm_settings.circuit_failure_threshold,
                llm_settings.circuit_cooldown_seconds,
                clock=clock,
            )
            for adapter in self._adapters
        }
        self.provider = "failover"
        self.model_name = self._adapters[0].model_name
        self.model_version = self._adapters[0].model_version
        self.last_call_details: list[LlmCallDetail] = []

    def explain(self, prompt: LlmPrompt) -> LlmDraft:
        """Return the first provider's draft; raise when none answers."""
        started = self._clock()
        details: list[LlmCallDetail] = []
        for adapter in self._adapters:
            provider = _provider_name(adapter)
            breaker = self._breakers[provider]
            if not breaker.allow():
                details.append(self._skipped(adapter, "circuit_open"))
                continue
            if details and self._clock() - started >= self._budget_seconds:
                details.append(self._skipped(adapter, "budget_exceeded"))
                continue
            try:
                draft = adapter.explain(prompt)
            except LlmProviderError:
                breaker.record_failure()
                details.extend(_attempt_details(adapter))
                continue
            breaker.record_success()
            details.extend(_attempt_details(adapter))
            self.last_call_details = details
            self.model_name = adapter.model_name
            self.model_version = adapter.model_version
            return draft
        self.last_call_details = details
        raise LlmProviderError("failover", "all_providers_failed")

    def _skipped(self, adapter: LlmAdapter, reason: str) -> LlmCallDetail:
        return LlmCallDetail(
            provider=_provider_name(adapter),
            model_name=adapter.model_name,
            model_version=adapter.model_version,
            error=reason,
        )

    def describe_call(
        self, prompt: LlmPrompt, draft: LlmDraft, response_ms: float
    ) -> LlmCallRecord:
        """Aggregate record: answering provider's model, all tokens, cost 0.

        The per-attempt detail (including each attempt's shadow cost)
        travels in `last_call_details`; this record names the provider
        that actually answered.
        """
        return LlmCallRecord(
            model_name=self.model_name,
            model_version=self.model_version,
            tokens_used=sum(detail.tokens_used for detail in self.last_call_details),
            response_ms=response_ms,
            estimated_cost=Decimal("0"),
        )
