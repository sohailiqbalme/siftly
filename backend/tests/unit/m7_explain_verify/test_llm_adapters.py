"""Unit tests for the real LLM adapters: Gemini, Groq, failover (FR-11).

Every provider call goes through httpx MockTransport — no network, no
real keys. Covers success shapes, 429/5xx/timeout/schema failures,
failover order, the circuit breaker, both-down and no-key fallback,
shadow-cost maths, and the verifier still blocking a tampered number
that arrives in a real-adapter-shaped draft.
"""

import json
import logging
from decimal import Decimal
from typing import Any
from unittest.mock import MagicMock, patch

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.modules.m7_explain_verify import api as m7_api
from app.modules.m7_explain_verify.adapters.adapter_factory import (
    build_default_llm_adapter,
)
from app.modules.m7_explain_verify.adapters.failover_llm_adapter import (
    FailoverLlmAdapter,
)
from app.modules.m7_explain_verify.adapters.gemini_llm_adapter import GeminiLlmAdapter
from app.modules.m7_explain_verify.adapters.groq_llm_adapter import GroqLlmAdapter
from app.modules.m7_explain_verify.adapters.llm_adapter import (
    LlmPrompt,
    LlmProviderError,
)
from app.modules.m7_explain_verify.adapters.prompt_builder import (
    build_prompt_text,
    question_language,
)
from app.modules.m7_explain_verify.adapters.provider_config import (
    load_llm_settings,
    shadow_cost_usd,
)
from tests.unit.m6_evidence.example_inputs import make_evidence, make_finding

pytestmark = pytest.mark.unit

GEMINI_KEY = "test-gemini-key"
GROQ_KEY = "test-groq-key"

GOOD_STATEMENTS: dict[str, Any] = {
    "statements": [
        {"kind": "plain", "text": "Here is what the verified figures show."},
        {
            "kind": "number",
            "text": "The recorded value is 0.120000.",
            "value": "0.120000",
            "evidence_index": 0,
        },
    ]
}

TAMPERED_STATEMENTS: dict[str, Any] = {
    "statements": [
        {
            "kind": "number",
            "text": "The recorded value is 0.990000.",
            "value": "0.990000",
            "evidence_index": 0,
        }
    ]
}


def _prompt(question: str | None = "What is the net margin?") -> LlmPrompt:
    return LlmPrompt(
        subject="analysis report for company comp-test",
        question=question,
        evidence=[make_evidence(result="0.120000")],
        findings=[make_finding("RULE-001", triggered=True, result="0.500000")],
    )


def _client(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _gemini_body(statements: dict[str, Any]) -> dict[str, Any]:
    return {
        "candidates": [{"content": {"parts": [{"text": json.dumps(statements)}]}}],
        "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 200},
        "modelVersion": "gemini-2.5-flash-001",
    }


def _groq_body(statements: dict[str, Any]) -> dict[str, Any]:
    return {
        "choices": [{"message": {"content": json.dumps(statements)}}],
        "usage": {"prompt_tokens": 800, "completion_tokens": 100},
        "model": "openai/gpt-oss-120b",
    }


def _gemini(handler: Any) -> GeminiLlmAdapter:
    return GeminiLlmAdapter(load_llm_settings(), GEMINI_KEY, http_client=_client(handler))


def _groq(handler: Any) -> GroqLlmAdapter:
    return GroqLlmAdapter(load_llm_settings(), GROQ_KEY, http_client=_client(handler))


# --- Prompt builder -------------------------------------------------------


def test_prompt_carries_exact_evidence_and_rules() -> None:
    text = build_prompt_text(_prompt())
    assert '"result": "0.120000"' in text
    assert "copy the evidence result" in text
    assert "JSON only" in text
    assert "No buy, sell, or hold advice" in text
    assert "Answer language: English" in text
    assert GEMINI_KEY not in text and GROQ_KEY not in text


def test_prompt_language_follows_question() -> None:
    assert question_language("What is the margin?") == "English"
    assert question_language(None) == "English"
    urdu = "منافع کا تناسب کیا ہے؟"
    assert question_language(urdu) == "Urdu"
    assert "Answer language: Urdu" in build_prompt_text(_prompt(urdu))


# --- Gemini ---------------------------------------------------------------


def test_gemini_success_shape_and_key_in_header_only() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["key_header"] = request.headers.get("x-goog-api-key")
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json=_gemini_body(GOOD_STATEMENTS))

    adapter = _gemini(handler)
    draft = adapter.explain(_prompt())
    assert [s.kind for s in draft.statements] == ["plain", "number"]
    assert draft.statements[1].value == "0.120000"
    assert seen["key_header"] == GEMINI_KEY
    assert GEMINI_KEY not in seen["url"]
    assert seen["url"].endswith(":generateContent")
    config = seen["payload"]["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert config["responseSchema"]["type"] == "OBJECT"
    assert config["maxOutputTokens"] == load_llm_settings().max_output_tokens
    detail = draft.details[0]
    assert detail.provider == "gemini"
    assert (detail.input_tokens, detail.output_tokens) == (1000, 200)
    assert detail.error is None
    record = adapter.describe_call(_prompt(), draft, 12.5)
    assert record.model_name == load_llm_settings().provider("gemini").model
    assert record.model_version == "gemini-2.5-flash-001"
    assert record.tokens_used == 1200
    assert record.estimated_cost == Decimal("0")


@pytest.mark.parametrize("status", [429, 500, 503])
def test_gemini_http_failure_raises_provider_error(status: int) -> None:
    adapter = _gemini(lambda request: httpx.Response(status, json={"error": "x"}))
    with pytest.raises(LlmProviderError) as exc_info:
        adapter.explain(_prompt())
    assert exc_info.value.provider == "gemini"
    assert exc_info.value.status_code == status
    assert GEMINI_KEY not in str(exc_info.value)
    assert exc_info.value.details[0].error == f"http_{status}"


def test_gemini_timeout_raises_provider_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("slow", request=request)

    adapter = _gemini(handler)
    with pytest.raises(LlmProviderError) as exc_info:
        adapter.explain(_prompt())
    assert exc_info.value.reason == "timeout"


@pytest.mark.parametrize(
    "body",
    [
        {"candidates": [{"content": {"parts": [{"text": "not json"}]}}]},
        {"candidates": [{"content": {"parts": [{"text": '{"statements": []}'}]}}]},
        {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": json.dumps({"statements": [{"kind": "number", "text": "x"}]})}
                        ]
                    }
                }
            ]
        },
        {"candidates": []},
    ],
)
def test_gemini_invalid_reply_is_provider_failure(body: dict[str, Any]) -> None:
    adapter = _gemini(lambda request: httpx.Response(200, json=body))
    with pytest.raises(LlmProviderError):
        adapter.explain(_prompt())


# --- Groq -----------------------------------------------------------------


def test_groq_success_shape_and_bearer_key() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json=_groq_body(GOOD_STATEMENTS))

    adapter = _groq(handler)
    draft = adapter.explain(_prompt())
    assert draft.statements[1].value == "0.120000"
    assert seen["auth"] == f"Bearer {GROQ_KEY}"
    assert GROQ_KEY not in seen["url"]
    assert seen["url"].endswith("/chat/completions")
    assert seen["payload"]["response_format"] == {"type": "json_object"}
    assert seen["payload"]["model"] == load_llm_settings().provider("groq").model
    detail = draft.details[0]
    assert detail.provider == "groq"
    assert (detail.input_tokens, detail.output_tokens) == (800, 100)
    record = adapter.describe_call(_prompt(), draft, 9.0)
    assert record.tokens_used == 900
    assert record.estimated_cost == Decimal("0")


@pytest.mark.parametrize("status", [429, 500])
def test_groq_http_failure_raises_provider_error(status: int) -> None:
    adapter = _groq(lambda request: httpx.Response(status, json={"error": "x"}))
    with pytest.raises(LlmProviderError) as exc_info:
        adapter.explain(_prompt())
    assert exc_info.value.provider == "groq"
    assert GROQ_KEY not in str(exc_info.value)


def test_groq_timeout_and_invalid_schema() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(LlmProviderError) as exc_info:
        _groq(timeout_handler).explain(_prompt())
    assert exc_info.value.reason == "timeout"

    bad = _groq(
        lambda request: httpx.Response(
            200, json={"choices": [{"message": {"content": '{"nope": 1}'}}]}
        )
    )
    with pytest.raises(LlmProviderError) as exc_info:
        bad.explain(_prompt())
    assert exc_info.value.reason == "invalid_schema"


# --- Shadow cost ----------------------------------------------------------


def test_shadow_cost_maths_from_config_table() -> None:
    llm = load_llm_settings()
    gemini = llm.provider("gemini")
    # Config: gemini input 0.30, output 2.50 USD per 1M tokens.
    cost = shadow_cost_usd(gemini, 1000, 200)
    assert cost == (Decimal(1000) * Decimal("0.30") + Decimal(200) * Decimal("2.50")) / Decimal(
        1_000_000
    )
    assert cost == Decimal("0.0008")
    groq = llm.provider("groq")
    assert shadow_cost_usd(groq, 800, 100) == Decimal("0.00018")
    assert llm.shadow_price_version == "2026-12-12-estimate"


def test_detail_shadow_cost_matches_tokens() -> None:
    adapter = _gemini(lambda request: httpx.Response(200, json=_gemini_body(GOOD_STATEMENTS)))
    draft = adapter.explain(_prompt())
    detail = draft.details[0]
    assert detail.shadow_cost_usd == Decimal("0.0008")
    assert detail.shadow_price_version == "2026-12-12-estimate"


# --- Failover -------------------------------------------------------------


def _failover(gemini_handler: Any, groq_handler: Any, clock: Any = None) -> FailoverLlmAdapter:
    llm = load_llm_settings()
    kwargs: dict[str, Any] = {"clock": clock} if clock is not None else {}
    return FailoverLlmAdapter([_gemini(gemini_handler), _groq(groq_handler)], llm, **kwargs)


def test_failover_uses_backup_after_primary_429() -> None:
    calls: list[str] = []

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        calls.append("gemini")
        return httpx.Response(429, json={"error": "quota"})

    def groq_handler(request: httpx.Request) -> httpx.Response:
        calls.append("groq")
        return httpx.Response(200, json=_groq_body(GOOD_STATEMENTS))

    adapter = _failover(gemini_handler, groq_handler)
    draft = adapter.explain(_prompt())
    assert calls == ["gemini", "groq"]
    assert draft.statements[1].value == "0.120000"
    assert [d.provider for d in draft.details] == ["gemini", "groq"]
    assert draft.details[0].error == "http_429"
    record = adapter.describe_call(_prompt(), draft, 20.0)
    assert record.model_name == load_llm_settings().provider("groq").model
    assert record.tokens_used == 900
    assert record.estimated_cost == Decimal("0")


def test_failover_primary_success_never_calls_backup() -> None:
    def groq_handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("backup must not be called")

    adapter = _failover(
        lambda request: httpx.Response(200, json=_gemini_body(GOOD_STATEMENTS)),
        groq_handler,
    )
    draft = adapter.explain(_prompt())
    assert draft.statements[1].value == "0.120000"
    assert [d.provider for d in draft.details] == ["gemini"]


def test_failover_both_down_raises() -> None:
    adapter = _failover(
        lambda request: httpx.Response(500, json={}),
        lambda request: httpx.Response(429, json={}),
    )
    with pytest.raises(LlmProviderError) as exc_info:
        adapter.explain(_prompt())
    assert exc_info.value.reason == "all_providers_failed"
    assert [d.error for d in exc_info.value.details] == ["http_500", "http_429"]


def test_circuit_breaker_skips_failing_primary_then_recovers() -> None:
    now = [1000.0]
    gemini_calls = [0]

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        gemini_calls[0] += 1
        if gemini_calls[0] <= 3:
            return httpx.Response(500, json={})
        return httpx.Response(200, json=_gemini_body(GOOD_STATEMENTS))

    adapter = _failover(
        gemini_handler,
        lambda request: httpx.Response(200, json=_groq_body(GOOD_STATEMENTS)),
        clock=lambda: now[0],
    )
    # Config threshold is 3: three failures open the breaker.
    for _ in range(3):
        adapter.explain(_prompt())
    assert gemini_calls[0] == 3
    skipped = adapter.explain(_prompt())
    assert gemini_calls[0] == 3  # skipped while the breaker is open
    assert skipped.details[0].error == "circuit_open"
    # After the cooldown a trial call is allowed and success closes it.
    now[0] += load_llm_settings().circuit_cooldown_seconds + 1
    draft = adapter.explain(_prompt())
    assert gemini_calls[0] == 4
    assert [d.provider for d in draft.details] == ["gemini"]
    assert draft.statements[1].value == "0.120000"


# --- Factory + api wiring -------------------------------------------------


def test_factory_no_keys_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(""))
    monkeypatch.setattr(settings, "groq_api_key", SecretStr("  "))
    assert build_default_llm_adapter() is None


def test_factory_one_key_and_both_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(lambda request: httpx.Response(500, json={}))
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(GEMINI_KEY))
    monkeypatch.setattr(settings, "groq_api_key", SecretStr(""))
    only_gemini = build_default_llm_adapter(http_client=client)
    assert isinstance(only_gemini, GeminiLlmAdapter)

    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(""))
    monkeypatch.setattr(settings, "groq_api_key", SecretStr(GROQ_KEY))
    only_groq = build_default_llm_adapter(http_client=client)
    assert isinstance(only_groq, GroqLlmAdapter)

    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(GEMINI_KEY))
    both = build_default_llm_adapter(http_client=client)
    assert isinstance(both, FailoverLlmAdapter)


def _explain_finding(adapter: Any = None) -> Any:
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    with (
        patch.object(m7_api, "get_company", return_value=MagicMock()),
        patch.object(m7_api, "list_valid_statements", return_value=["stmt"]),
        patch.object(m7_api, "list_latest_findings", return_value=[finding]),
    ):
        return m7_api.explain_finding(MagicMock(), "comp-test", "RULE-001", adapter=adapter)


def test_api_no_key_path_is_honest_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(""))
    monkeypatch.setattr(settings, "groq_api_key", SecretStr(""))
    explanation = _explain_finding()
    assert explanation.mode == "deterministic_fallback"
    assert "liquidity finding was raised" in explanation.answer_text
    assert "0.500000" not in explanation.answer_text  # no raw stored values
    assert explanation.claims == []


def test_api_both_providers_down_falls_back() -> None:
    adapter = _failover(
        lambda request: httpx.Response(429, json={}),
        lambda request: httpx.Response(500, json={}),
    )
    explanation = _explain_finding(adapter=adapter)
    assert explanation.mode == "deterministic_fallback"
    assert "liquidity finding was raised" in explanation.answer_text
    assert explanation.claims == []


def test_api_real_adapter_good_draft_verifies() -> None:
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    statements = {
        "statements": [
            {
                "kind": "evaluative",
                "text": "This finding needs attention.",
                "finding_id": finding.finding_id,
                "label": "risk_finding",
            },
            {
                "kind": "number",
                "text": "The recorded value is 0.500000.",
                "value": "0.500000",
                "evidence_index": 0,
            },
        ]
    }
    adapter = _gemini(lambda request: httpx.Response(200, json=_gemini_body(statements)))
    explanation = _explain_finding(adapter=adapter)
    assert explanation.mode == "llm_verified"
    assert "0.500000" in explanation.answer_text
    assert all(check.supported for check in explanation.claims)


def test_verifier_blocks_tampered_number_from_real_adapter() -> None:
    adapter = _gemini(lambda request: httpx.Response(200, json=_gemini_body(TAMPERED_STATEMENTS)))
    explanation = _explain_finding(adapter=adapter)
    assert explanation.mode == "deterministic_fallback"
    assert "0.990000" not in explanation.answer_text
    assert explanation.claims[0].supported is False


def test_call_log_lines_per_attempt_without_keys(
    caplog: pytest.LogCaptureFixture,
) -> None:
    matching = {
        "statements": [
            {
                "kind": "number",
                "text": "The recorded value is 0.500000.",
                "value": "0.500000",
                "evidence_index": 0,
            }
        ]
    }
    adapter = _failover(
        lambda request: httpx.Response(429, json={}),
        lambda request: httpx.Response(200, json=_groq_body(matching)),
    )
    with caplog.at_level(logging.INFO, logger="app.modules.m7_explain_verify.domain.call_log"):
        explanation = _explain_finding(adapter=adapter)
    assert explanation.mode == "llm_verified"
    lines = [line for line in caplog.text.splitlines() if "llm_call" in line]
    assert len(lines) == 2
    assert "provider=gemini" in lines[0] and "error=http_429" in lines[0]
    assert "provider=groq" in lines[1]
    assert "shadow_cost_usd=0.00018" in lines[1]
    assert "estimated_cost=0 USD" in lines[1]
    assert GEMINI_KEY not in caplog.text and GROQ_KEY not in caplog.text


def test_groq_accepts_empty_string_optional_fields_and_sets_low_reasoning() -> None:
    """OpenAI-compatible JSON replies with "" optional fields parse cleanly."""
    seen_payload: dict[str, Any] = {}
    body = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "statements": [
                                {
                                    "kind": "number",
                                    "text": "The recorded value is 0.120000.",
                                    "value": "0.120000",
                                    "evidence_index": 0,
                                    "finding_id": "",
                                    "label": "",
                                    "hypothesis": False,
                                }
                            ]
                        }
                    )
                }
            }
        ],
        "usage": {"prompt_tokens": 50, "completion_tokens": 20},
        "model": "openai/gpt-oss-120b",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        seen_payload.update(json.loads(request.content))
        return httpx.Response(200, json=body)

    draft = _groq(handler).explain(_prompt())
    assert seen_payload["reasoning_effort"] == "low"
    assert draft.statements[0].finding_id is None
    assert draft.statements[0].label is None
