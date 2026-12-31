"""LLM failover safety, fact pack, quota and rate-limit tests (FR-11, FR-24).

Every adapter failure must be sanitized so the backup is tried; token
counts are validated; attempts are deadline-budgeted; attempt details
are immutable; the circuit breaker allows one half-open trial; the
draft schema is bounded; the fact pack carries metric context with
sanitized finding reasons; cited evidence is supporting checks only.
"""

import json
import threading
from decimal import Decimal
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.contracts.assistant import ExplanationStatement, LlmCallRecord
from app.modules.m7_explain_verify.adapters import adapter_factory
from app.modules.m7_explain_verify.adapters.circuit_breaker import CircuitBreaker
from app.modules.m7_explain_verify.adapters.draft_parser import parse_draft_json
from app.modules.m7_explain_verify.adapters.failover_llm_adapter import (
    FailoverLlmAdapter,
)
from app.modules.m7_explain_verify.adapters.gemini_llm_adapter import GeminiLlmAdapter
from app.modules.m7_explain_verify.adapters.groq_llm_adapter import GroqLlmAdapter
from app.modules.m7_explain_verify.adapters.llm_adapter import (
    EvidenceContext,
    LlmDraft,
    LlmPrompt,
    LlmProviderError,
)
from app.modules.m7_explain_verify.adapters.prompt_builder import (
    build_prompt_text,
    question_language,
)
from app.modules.m7_explain_verify.adapters.provider_config import (
    load_llm_settings,
    parse_llm_settings,
)
from app.modules.m7_explain_verify.domain.call_log import log_llm_call
from app.modules.m7_explain_verify.domain.errors import ExplainDomainError
from app.modules.m7_explain_verify.domain.explanation import assemble_explanation
from app.modules.m7_explain_verify.domain.llm_quota import DailyLlmQuota
from app.modules.m7_explain_verify.domain.rate_limit import (
    check_explain_rate_limit,
)
from app.modules.m7_explain_verify.domain.verifier import verify_statements
from tests.unit.m6_evidence.example_inputs import make_evidence, make_finding

pytestmark = pytest.mark.unit

GOOD = {
    "statements": [
        {
            "kind": "number",
            "text": "The recorded value is 0.120000.",
            "value": "0.120000",
            "evidence_index": 0,
        }
    ]
}


def _prompt(**kwargs: Any) -> LlmPrompt:
    return LlmPrompt(
        subject="analysis report for company comp-test",
        question="What is the net margin?",
        evidence=[make_evidence(result="0.120000")],
        **kwargs,
    )


def _client(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _gemini(handler: Any) -> GeminiLlmAdapter:
    return GeminiLlmAdapter(load_llm_settings(), "test-key", http_client=_client(handler))


def _groq(handler: Any) -> GroqLlmAdapter:
    return GroqLlmAdapter(load_llm_settings(), "test-key", http_client=_client(handler))


def _gemini_body(statements: Any, usage: Any = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "candidates": [{"content": {"parts": [{"text": json.dumps(statements)}]}}],
        "modelVersion": "gemini-test-001",
    }
    if usage is not None:
        body["usageMetadata"] = usage
    return body


def _groq_body(statements: Any, usage: Any = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "choices": [{"message": {"content": json.dumps(statements)}}],
        "model": "groq-test-model",
    }
    if usage is not None:
        body["usage"] = usage
    return body


# --- Token validation: negative / float / bool / text usage fails over ---


@pytest.mark.parametrize(
    "usage",
    [
        {"promptTokenCount": -5, "candidatesTokenCount": 10},
        {"promptTokenCount": 1.5, "candidatesTokenCount": 10},
        {"promptTokenCount": True, "candidatesTokenCount": 10},
        {"promptTokenCount": "many", "candidatesTokenCount": 10},
        "not-a-dict",
    ],
)
def test_invalid_token_usage_is_provider_failure(usage: Any) -> None:
    adapter = _gemini(lambda r: httpx.Response(200, json=_gemini_body(GOOD, usage)))
    with pytest.raises(LlmProviderError) as exc_info:
        adapter.explain(_prompt())
    assert exc_info.value.reason == "invalid_token_usage"


def test_invalid_token_usage_fails_over_to_backup() -> None:
    failover = FailoverLlmAdapter(
        [
            _gemini(
                lambda r: httpx.Response(
                    200,
                    json=_gemini_body(GOOD, {"promptTokenCount": -1, "candidatesTokenCount": 0}),
                )
            ),
            _groq(
                lambda r: httpx.Response(
                    200,
                    json=_groq_body(GOOD, {"prompt_tokens": 10, "completion_tokens": 5}),
                )
            ),
        ],
        load_llm_settings(),
    )
    draft = failover.explain(_prompt())
    assert [d.provider for d in draft.details] == ["gemini", "groq"]
    assert draft.details[0].error == "invalid_token_usage"


# --- All adapter failures wrapped so the backup is tried ---


def test_unexpected_adapter_exception_fails_over() -> None:
    class _ExplodingAdapter:
        provider = "exploding"
        model_name = "exploding-model"
        model_version = "1"

        def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
            raise RuntimeError("boom with secret detail")

        def describe_call(self, prompt: Any, draft: Any, response_ms: float) -> Any:
            raise AssertionError("not called")

    failover = FailoverLlmAdapter(
        [
            _ExplodingAdapter(),
            _groq(lambda r: httpx.Response(200, json=_groq_body(GOOD))),
        ],
        load_llm_settings(),
    )
    draft = failover.explain(_prompt())
    assert draft.details[0].error == "provider_error"
    assert "secret" not in str(draft.details[0])


def test_client_exception_inside_http_adapter_is_sanitized() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise ValueError("client bug with secret detail")

    adapter = _gemini(handler)
    with pytest.raises(LlmProviderError) as exc_info:
        adapter.explain(_prompt())
    assert exc_info.value.reason == "provider_error"
    assert "secret" not in str(exc_info.value)


def test_schema_invalid_reply_still_records_token_usage() -> None:
    adapter = _gemini(
        lambda r: httpx.Response(
            200,
            json=_gemini_body(
                {"nope": 1},
                {"promptTokenCount": 1000, "candidatesTokenCount": 200},
            ),
        )
    )
    with pytest.raises(LlmProviderError) as exc_info:
        adapter.explain(_prompt())
    assert exc_info.value.reason == "invalid_schema"
    detail = exc_info.value.details[0]
    assert (detail.input_tokens, detail.output_tokens) == (1000, 200)
    assert detail.shadow_cost_usd == Decimal("0.0008")


# --- Draft schema bounds ---


@pytest.mark.parametrize(
    "payload",
    [
        {"statements": [{"kind": "plain", "text": "x"}] * 9},
        {"statements": [{"kind": "plain", "text": "x" * 1001}]},
        {"statements": [{"kind": "plain", "text": "x", "surprise": 1}]},
        {"statements": [{"kind": "plain", "text": "x"}], "surprise": 1},
        {"statements": [{"kind": "number", "text": "x", "value": "1", "evidence_index": -1}]},
    ],
)
def test_draft_schema_bounds_enforced(payload: Any) -> None:
    with pytest.raises(LlmProviderError) as exc_info:
        parse_draft_json(json.dumps(payload), "gemini")
    assert exc_info.value.reason == "invalid_schema"


# --- Deadline budgeting ---


def test_attempt_timeout_bounded_by_remaining_budget() -> None:
    seen_timeouts: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_timeouts.append(request.extensions["timeout"]["read"])
        return httpx.Response(200, json=_gemini_body(GOOD))

    adapter = _gemini(handler)
    adapter.explain(_prompt(), deadline_seconds=0.25)
    assert seen_timeouts == [0.25]


def test_failover_passes_remaining_budget_to_backup() -> None:
    now = [1000.0]
    deadlines: list[float | None] = []

    class _SlowFailAdapter:
        provider = "slow"
        model_name = "slow-model"
        model_version = "1"

        def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
            deadlines.append(deadline_seconds)
            now[0] += 9.0  # primary burns 9s of the 12s budget
            raise LlmProviderError("slow", "timeout")

        def describe_call(self, prompt: Any, draft: Any, response_ms: float) -> Any:
            raise AssertionError("not called")

    class _BackupAdapter:
        provider = "backup"
        model_name = "backup-model"
        model_version = "1"

        def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
            deadlines.append(deadline_seconds)
            return LlmDraft(statements=[])

        def describe_call(self, prompt: Any, draft: Any, response_ms: float) -> Any:
            raise AssertionError("not called")

    failover = FailoverLlmAdapter(
        [_SlowFailAdapter(), _BackupAdapter()],
        load_llm_settings(),
        clock=lambda: now[0],
    )
    failover.explain(_prompt())
    budget = load_llm_settings().total_budget_seconds
    assert deadlines[0] == budget
    assert deadlines[1] == budget - 9.0


def test_exhausted_budget_skips_backup() -> None:
    now = [1000.0]

    class _SlowFailAdapter:
        provider = "slow"
        model_name = "slow-model"
        model_version = "1"

        def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
            now[0] += 60.0
            raise LlmProviderError("slow", "timeout")

        def describe_call(self, prompt: Any, draft: Any, response_ms: float) -> Any:
            raise AssertionError("not called")

    backup_calls = [0]

    def groq_handler(request: httpx.Request) -> httpx.Response:
        backup_calls[0] += 1
        return httpx.Response(200, json=_groq_body(GOOD))

    failover = FailoverLlmAdapter(
        [_SlowFailAdapter(), _groq(groq_handler)],
        load_llm_settings(),
        clock=lambda: now[0],
    )
    with pytest.raises(LlmProviderError) as exc_info:
        failover.explain(_prompt())
    assert backup_calls[0] == 0
    assert exc_info.value.details[-1].error == "budget_exceeded"


# --- Circuit breaker: lock + single half-open trial ---


def test_breaker_allows_single_half_open_trial() -> None:
    now = [0.0]
    breaker = CircuitBreaker(1, 10.0, clock=lambda: now[0])
    breaker.record_failure()
    assert breaker.allow() is False
    now[0] += 11.0
    assert breaker.allow() is True  # the one trial
    assert breaker.allow() is False  # concurrent callers turned away
    breaker.record_failure()
    assert breaker.allow() is False  # reopened
    now[0] += 11.0
    assert breaker.allow() is True
    breaker.record_success()
    assert breaker.allow() is True
    assert breaker.allow() is True  # closed: everyone allowed


def test_breaker_trial_abandon_releases_slot() -> None:
    now = [0.0]
    breaker = CircuitBreaker(1, 10.0, clock=lambda: now[0])
    breaker.record_failure()
    now[0] += 11.0
    assert breaker.allow() is True
    breaker.abandon_trial()
    assert breaker.allow() is True


# --- Concurrency cap ---


def test_concurrency_cap_rejects_beyond_limit() -> None:
    started = threading.Event()
    release = threading.Event()
    calls = [0]
    lock = threading.Lock()

    def handler(request: httpx.Request) -> httpx.Response:
        with lock:
            calls[0] += 1
            if calls[0] >= 4:
                started.set()
        release.wait(timeout=5)
        return httpx.Response(200, json=_gemini_body(GOOD))

    adapter = _gemini(handler)
    threads = [
        threading.Thread(target=lambda: adapter.explain(_prompt(), deadline_seconds=5))
        for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    assert started.wait(timeout=5)
    with pytest.raises(LlmProviderError) as exc_info:
        adapter.explain(_prompt(), deadline_seconds=0.2)
    assert exc_info.value.reason == "concurrency_limit"
    release.set()
    for thread in threads:
        thread.join(timeout=5)


# --- Immutable attempt details ---


def test_adapter_has_no_shared_mutable_attempt_state() -> None:
    adapter = _gemini(lambda r: httpx.Response(200, json=_gemini_body(GOOD)))
    first = adapter.explain(_prompt())
    assert not hasattr(adapter, "last_call_details")
    assert adapter.model_version == load_llm_settings().provider("gemini").model
    assert first.details[0].model_version == "gemini-test-001"
    second = adapter.explain(_prompt())
    assert first.details is not second.details


# --- Fact pack context + sanitized reasons + explicit language ---


def test_fact_pack_carries_metric_context_and_as_of() -> None:
    prompt = _prompt(
        evidence_context=[
            EvidenceContext(
                metric_name="Net margin",
                period="2024-09-30",
                unit="ratio",
                currency="",
            )
        ]
    )
    text = build_prompt_text(prompt)
    assert '"metric_name": "Net margin"' in text
    assert '"period": "2024-09-30"' in text
    assert '"unit": "ratio"' in text
    assert '"currency": "not available"' in text
    assert '"source": "SEC_EDGAR"' in text
    # as_of is the period/filing date, never the calculation timestamp
    # (2024-10-15), which is labelled calculated_at instead.
    assert '"as_of": "2024-09-30"' in text
    assert '"calculated_at": "2024-10-15"' in text


def test_fact_pack_as_of_and_currency_pass_through_from_context() -> None:
    """Caller-supplied filing date + statement currency reach the fact pack."""
    prompt = _prompt(
        evidence_context=[
            EvidenceContext(
                metric_name="Operating cash flow",
                period="2024-09-30",
                unit="USD",
                currency="PKR",
                as_of="2024-11-02",
            )
        ]
    )
    text = build_prompt_text(prompt)
    assert '"currency": "PKR"' in text  # statement currency, not unit-derived
    assert '"as_of": "2024-11-02"' in text


def test_fact_pack_display_value_uses_metric_specific_forms() -> None:
    """Growth is signed and the score reads out of nine, as in the summary."""
    prompt = LlmPrompt(
        subject="report",
        evidence=[
            make_evidence(result="0.178000"),
            make_evidence(result="8"),
            make_evidence(result="0.120000"),
            make_evidence(result="19300000000"),
        ],
        evidence_context=[
            EvidenceContext(metric_id="MET-001", metric_name="Revenue growth", unit="ratio"),
            EvidenceContext(metric_id="MET-024", metric_name="Piotroski F-Score", unit="points"),
            EvidenceContext(metric_id="MET-005", metric_name="Net margin", unit="ratio"),
            EvidenceContext(
                metric_id="MET-014", metric_name="Operating cash flow", unit="USD", currency="USD"
            ),
        ],
    )
    text = build_prompt_text(prompt)
    assert '"display_value": "+17.8%"' in text
    assert '"display_value": "8 of 9"' in text
    assert '"display_value": "12.0%"' in text
    assert '"display_value": "≈ $19.3 billion"' in text
    # Metric codes drive the form but never reach the model as text.
    assert "MET-001" not in text
    assert "MET-024" not in text


def test_fact_pack_strips_unlinked_numbers_from_finding_reason() -> None:
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    finding = finding.model_copy(
        update={"reason": "current ratio 0.500000 is below 999999 threshold"}
    )
    prompt = LlmPrompt(
        subject="finding",
        evidence=[finding.evidence],
        findings=[finding],
    )
    text = build_prompt_text(prompt)
    assert "999999" not in text
    assert "[see evidence]" in text
    assert "0.500000" in text  # linked figure stays


def test_answer_language_explicit_choice_beats_script() -> None:
    assert question_language("net margin kya hai?", "ur") == "Urdu"
    assert question_language("خالص منافع کیا ہے؟", "en") == "English"
    assert question_language("خالص منافع کیا ہے؟") == "Urdu"
    prompt = _prompt(language="ur")
    assert "Answer language: Urdu" in build_prompt_text(prompt)


# --- Cited evidence: supporting checks only ---


def test_cited_evidence_is_supporting_checks_only() -> None:
    evidence = [
        make_evidence(result="0.120000"),
        make_evidence(result="0.500000"),
        make_evidence(result="0.990000"),
    ]
    statements = [
        ExplanationStatement(
            kind="number",
            text="The recorded value is 0.500000.",
            value="0.500000",
            evidence_index=1,
        )
    ]
    checks = verify_statements(statements, evidence)
    explanation = assemble_explanation(statements, checks, evidence, "fallback.")
    assert explanation.mode == "llm_verified"
    assert explanation.cited_evidence == [evidence[1]]


# --- Malformed config fails closed ---


def _raw_config() -> dict[str, Any]:
    return {
        "llm": {
            "primary": "gemini",
            "backup": "groq",
            "total_budget_seconds": 12,
            "max_output_tokens": 400,
            "temperature": 0.2,
            "gemini": {
                "model": "gemini-test",
                "timeout_seconds": 7,
                "base_url": "https://generativelanguage.googleapis.com/v1beta",
            },
            "groq": {
                "model": "groq-test",
                "timeout_seconds": 4,
                "base_url": "https://api.groq.com/openai/v1",
            },
            "circuit_breaker": {"failure_threshold": 3, "cooldown_seconds": 300},
            "shadow_price_usd_per_1m_tokens": {
                "version": "test-estimate",
                "gemini": {"input": "0.30", "output": "2.50"},
                "groq": {"input": "0.15", "output": "0.60"},
            },
        }
    }


@pytest.mark.parametrize(
    "mutate",
    [
        lambda c: c["llm"]["gemini"].update(base_url="http://example.com/v1"),
        lambda c: c["llm"]["gemini"].update(model="  "),
        lambda c: c["llm"]["gemini"].update(timeout_seconds=0),
        lambda c: c["llm"].update(total_budget_seconds=-1),
        lambda c: c["llm"].update(temperature=9),
        lambda c: c["llm"].update(max_output_tokens=0),
        lambda c: c["llm"]["shadow_price_usd_per_1m_tokens"]["gemini"].update(input="-1"),
        lambda c: c["llm"]["circuit_breaker"].update(failure_threshold=0),
    ],
)
def test_malformed_llm_config_fails_closed(mutate: Any) -> None:
    config = _raw_config()
    mutate(config)
    with pytest.raises(ValueError):
        parse_llm_settings(config)


def test_factory_unknown_provider_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    config = _raw_config()
    config["llm"]["primary"] = "unknown-provider"
    config["llm"]["unknown-provider"] = config["llm"]["gemini"]
    config["llm"]["shadow_price_usd_per_1m_tokens"]["unknown-provider"] = {
        "input": "0.30",
        "output": "2.50",
    }
    settings = parse_llm_settings(config)
    with pytest.raises(ValueError, match="unknown provider"):
        adapter_factory.build_default_llm_adapter(settings)


def test_factory_cache_key_holds_no_plain_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import settings as app_settings

    monkeypatch.setattr(app_settings, "gemini_api_key", SecretStr("plain-secret-key"))
    monkeypatch.setattr(app_settings, "groq_api_key", SecretStr(""))
    adapter_factory.build_default_llm_adapter()
    assert adapter_factory._cache
    for cache_key in adapter_factory._cache:
        assert "plain-secret-key" not in cache_key
        assert all("plain-secret-key" not in part for part in cache_key)


# --- Daily quota + explain rate limit ---


def test_daily_quota_caps_and_resets_next_day() -> None:
    from datetime import date

    today = [date(2026, 12, 12)]
    quota = DailyLlmQuota(daily_cap=2, today=lambda: today[0])
    assert quota.try_acquire() is True
    assert quota.try_acquire() is True
    assert quota.try_acquire() is False
    today[0] = date(2026, 12, 13)
    assert quota.try_acquire() is True


def test_explain_rate_limit_raises_429() -> None:
    ip = "203.0.113.99"
    for _ in range(30):
        check_explain_rate_limit(ip)
    with pytest.raises(ExplainDomainError) as exc_info:
        check_explain_rate_limit(ip)
    assert exc_info.value.code == "rate_limited"
    assert exc_info.value.status_code == 429


# --- Call log sanitization ---


def test_call_log_sanitizes_provider_controlled_strings(
    caplog: pytest.LogCaptureFixture,
) -> None:
    record = LlmCallRecord(
        model_name="evil\nllm_call model=forged",
        model_version="v1 injected=1",
        tokens_used=1,
        response_ms=1.0,
        estimated_cost=Decimal("0"),
    )
    with caplog.at_level("INFO", logger="app.modules.m7_explain_verify.domain.call_log"):
        log_llm_call(record, provider="gemini\nforged", error="http_429 x")
    lines = [line for line in caplog.text.splitlines() if "llm_call" in line]
    assert len(lines) == 1
    assert "forged" in lines[0]  # sanitized into the same line, not a new one
    assert "injected=1" not in lines[0]


def test_statement_context_by_period_currency_and_filed_date(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Currency/as-of come from validated statements; conflicts -> not available."""
    from datetime import UTC, date, datetime
    from unittest.mock import MagicMock

    from app.contracts.canonical import FinancialStatement
    from app.modules.m7_explain_verify import api as m7_api

    def _stmt(currency: str, filed: datetime) -> FinancialStatement:
        return FinancialStatement(
            statement_id=f"stmt-{currency}",
            company_id="comp-test",
            filing_type="10-K",
            period_end=date(2024, 9, 30),
            period_type="annual",
            currency=currency,
            provider="SEC_EDGAR",
            filing_reference="accn-1",
            filed_at=filed,
            items={},
        )

    monkeypatch.setattr(
        m7_api,
        "list_valid_statements",
        lambda db, company_id: [_stmt("PKR", datetime(2024, 11, 2, tzinfo=UTC))],
    )
    context = m7_api._statement_context_by_period(MagicMock(), "comp-test")
    assert context == {"2024-09-30": ("PKR", "2024-11-02")}

    monkeypatch.setattr(
        m7_api,
        "list_valid_statements",
        lambda db, company_id: [
            _stmt("PKR", datetime(2024, 11, 2, tzinfo=UTC)),
            _stmt("USD", datetime(2024, 11, 3, tzinfo=UTC)),
        ],
    )
    context = m7_api._statement_context_by_period(MagicMock(), "comp-test")
    assert context["2024-09-30"][0] == ""  # ambiguous currency: not available
