"""Shared behaviour of the real HTTP LLM adapters (Gemini, Groq).

A subclass only knows its provider's request shape and where the reply
text and token usage sit in the response. Timing, draft parsing,
per-attempt NFR-9 detail (tokens, latency, cost 0, shadow cost), and
failure recording live here so every provider behaves the same.

Failure safety: EVERY failure of an attempt — timeout, network, HTTP
status, malformed JSON, schema-invalid draft, invalid token counts,
or an unexpected client exception — leaves this adapter as a sanitized
`LlmProviderError` carrying only a reason category and the attempt
detail, so the failover adapter always gets its chance with the
backup. No exception text, response body, prompt, or key is copied
into the error or any log. Token usage reported before a failure
(for example a schema-invalid reply) is still recorded.

Concurrency: a small semaphore caps simultaneous calls per provider
on the cached adapter; attempt state travels in the returned draft /
raised error as immutable details, never in shared mutable attributes.
"""

import logging
import re
import threading
import time
from dataclasses import replace
from decimal import Decimal

import httpx

from app.contracts.assistant import LlmCallRecord
from app.core.http_client import build_http_client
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

logger = logging.getLogger(__name__)

# Provisional concurrency cap per provider, from config/providers.yaml
# (llm.max_concurrent_calls, parsed into LlmSettings). Small on
# purpose: free tiers rate-limit quickly. TODO(supervisor): confirm.
DEFAULT_MAX_CONCURRENT_CALLS = 4
MAX_CONCURRENT_CALLS = DEFAULT_MAX_CONCURRENT_CALLS

_SAFE_MODEL_CHARS = re.compile(r"[^A-Za-z0-9._/-]+")


def sanitize_model_name(value: str) -> str:
    """Make a provider-returned model string safe for logs and records.

    The returned model name is provider-controlled text; strip anything
    outside a conservative charset (newlines included) and cap the
    length so it can never inject log lines or smuggle other content.
    """
    cleaned = _SAFE_MODEL_CHARS.sub("-", value.strip())[:128].strip("-")
    return cleaned or "unknown-model"


def validate_token_count(value: object, provider: str) -> int:
    """Return a provider token count, or fail as a provider error.

    Only a non-negative integer is accepted: negative, float, boolean,
    or non-numeric usage fields mean the reply cannot be trusted for
    NFR-9 accounting, so the attempt fails over instead of recording
    invented numbers. A missing field is 0 (usage not reported).
    """
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise LlmProviderError(provider, "invalid_token_usage")
    return value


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
        self._client = (
            http_client
            if http_client is not None
            else build_http_client(timeout_seconds=provider_settings.timeout_seconds)
        )
        self._owns_client = http_client is None
        self._semaphore = threading.BoundedSemaphore(max(1, llm_settings.max_concurrent_calls))
        # Immutable identity from config; the model version a provider
        # actually returns travels in each attempt detail, never by
        # mutating these shared attributes.
        self.provider = provider_settings.provider
        self.model_name = provider_settings.model
        self.model_version = provider_settings.model

    def _call_provider(self, prompt_text: str, timeout_seconds: float) -> tuple[str, int, int, str]:
        """Return (reply text, input tokens, output tokens, returned model)."""
        raise NotImplementedError

    def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
        """Call the provider once; raise `LlmProviderError` on any failure.

        `deadline_seconds` is the remaining total budget from the
        failover adapter; the per-attempt timeout is the smaller of the
        config timeout and the remaining budget.
        """
        timeout = self._provider_settings.timeout_seconds
        if deadline_seconds is not None:
            timeout = min(timeout, deadline_seconds)
        if timeout <= 0:
            detail = self._detail(time.perf_counter(), error="budget_exceeded")
            raise LlmProviderError(self.provider, "budget_exceeded", details=(detail,))
        if not self._semaphore.acquire(timeout=timeout):
            detail = self._detail(time.perf_counter(), error="concurrency_limit")
            raise LlmProviderError(self.provider, "concurrency_limit", details=(detail,))
        started = time.perf_counter()
        try:
            try:
                text, input_tokens, output_tokens, returned_model = self._call_provider(
                    build_prompt_text(prompt), timeout
                )
            except LlmProviderError as exc:
                detail = self._detail(
                    started,
                    input_tokens=exc.input_tokens,
                    output_tokens=exc.output_tokens,
                    error=exc.reason,
                )
                raise LlmProviderError(
                    exc.provider,
                    exc.reason,
                    exc.status_code,
                    input_tokens=exc.input_tokens,
                    output_tokens=exc.output_tokens,
                    details=(detail,),
                ) from exc
            try:
                draft = parse_draft_json(text, self.provider)
            except LlmProviderError as exc:
                # Schema-invalid reply: usage was still consumed and is
                # recorded on the attempt detail before failing over.
                detail = self._detail(
                    started,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    error=exc.reason,
                )
                raise LlmProviderError(
                    exc.provider,
                    exc.reason,
                    exc.status_code,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    details=(detail,),
                ) from exc
        except LlmProviderError:
            raise
        except Exception as exc:
            # Any other adapter failure (client bug, unexpected payload
            # shape) is sanitized to a reason category so the backup
            # provider is still tried; only the exception type is logged.
            logger.warning(
                "llm provider attempt failed unexpectedly: provider=%s error_type=%s",
                self.provider,
                type(exc).__name__,
            )
            detail = self._detail(started, error="provider_error")
            raise LlmProviderError(self.provider, "provider_error", details=(detail,)) from exc
        finally:
            self._semaphore.release()
        detail = self._detail(started, input_tokens=input_tokens, output_tokens=output_tokens)
        if returned_model:
            detail = replace(detail, model_version=sanitize_model_name(returned_model))
        return LlmDraft(statements=draft.statements, details=(detail,))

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
        """NFR-9 record from the draft's own attempt details (cost 0)."""
        detail = draft.details[-1] if draft.details else None
        return LlmCallRecord(
            model_name=detail.model_name if detail is not None else self.model_name,
            model_version=(detail.model_version if detail is not None else self.model_version),
            tokens_used=detail.tokens_used if detail is not None else 0,
            response_ms=response_ms,
            estimated_cost=Decimal("0"),
        )

    def close(self) -> None:
        """Close the HTTP client when this adapter created it."""
        if self._owns_client:
            self._client.close()
