"""Failover across LLM providers: primary first, then backup (FR-24).

Any provider failure — 429, 5xx, timeout, network, schema-invalid
reply, invalid token counts, or an unexpected adapter exception —
moves to the next provider inside the config time budget. Each attempt
receives the remaining budget as its deadline, so per-provider
timeouts can never overrun the total. A per-provider circuit breaker
skips a repeatedly failing provider for its cooldown, then allows a
single half-open trial. When every provider fails or is skipped, this
raises `LlmProviderError` and the caller shows the deterministic
fallback; unverified text is never shown.

Attempt details are immutable and travel with the returned draft (or
the raised error), never in shared mutable adapter attributes, so the
cached failover adapter is safe under concurrent requests.
"""

import logging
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

logger = logging.getLogger(__name__)


def _provider_name(adapter: LlmAdapter) -> str:
    """The adapter's provider name, falling back to its model name."""
    provider = getattr(adapter, "provider", None)
    return provider if isinstance(provider, str) and provider else adapter.model_name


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
        # Immutable identity: the primary's model. The model that
        # actually answered travels in the draft's attempt details.
        self.model_name = self._adapters[0].model_name
        self.model_version = self._adapters[0].model_version

    def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
        """Return the first provider's draft; raise when none answers.

        The total budget is the smaller of the config budget and any
        caller deadline; each attempt is handed the time remaining.
        """
        budget = self._budget_seconds
        if deadline_seconds is not None:
            budget = min(budget, deadline_seconds)
        started = self._clock()
        details: list[LlmCallDetail] = []
        for adapter in self._adapters:
            provider = _provider_name(adapter)
            remaining = budget - (self._clock() - started)
            if remaining <= 0:
                details.append(self._skipped(adapter, "budget_exceeded"))
                continue
            breaker = self._breakers[provider]
            if not breaker.allow():
                details.append(self._skipped(adapter, "circuit_open"))
                continue
            try:
                draft = adapter.explain(prompt, deadline_seconds=remaining)
            except LlmProviderError as exc:
                breaker.record_failure()
                if exc.details:
                    details.extend(exc.details)
                else:
                    details.append(self._skipped(adapter, exc.reason))
                continue
            except BaseException as exc:
                if not isinstance(exc, Exception):
                    # KeyboardInterrupt/SystemExit: release any claimed
                    # half-open trial so the breaker is not stuck.
                    breaker.abandon_trial()
                    raise
                # A non-provider exception from an adapter must not stop
                # failover; sanitize it to a reason category.
                logger.warning(
                    "llm adapter failed unexpectedly: provider=%s error_type=%s",
                    provider,
                    type(exc).__name__,
                )
                breaker.record_failure()
                details.append(self._skipped(adapter, "provider_error"))
                continue
            breaker.record_success()
            details.extend(draft.details)
            return LlmDraft(statements=draft.statements, details=tuple(details))
        raise LlmProviderError("failover", "all_providers_failed", details=tuple(details))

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

        Read from the draft's immutable attempt details: the last
        successful attempt names the model, and every attempt's tokens
        (failed ones included) are summed.
        """
        answering = next(
            (detail for detail in reversed(draft.details) if detail.error is None),
            draft.details[-1] if draft.details else None,
        )
        return LlmCallRecord(
            model_name=(answering.model_name if answering is not None else self.model_name),
            model_version=(
                answering.model_version if answering is not None else self.model_version
            ),
            tokens_used=sum(detail.tokens_used for detail in draft.details),
            response_ms=response_ms,
            estimated_cost=Decimal("0"),
        )

    def close(self) -> None:
        """Close every child adapter that owns an HTTP client."""
        for adapter in self._adapters:
            close = getattr(adapter, "close", None)
            if callable(close):
                close()
