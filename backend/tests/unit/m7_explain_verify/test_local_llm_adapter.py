"""Unit tests for the optional local LLM adapter (FR-11, night run T3).

TEST-ONLY fake server: every "local server" here is an httpx
MockTransport handler — no network, no real model, no real key. The
model name and figures below are synthetic fixtures, never sample data
for the product. Covers the normal answer, timeout, malformed replies,
the verifier blocking a wrong number from a local draft, no-evidence
text, loopback-only locality (non-local URLs rejected unless the
explicit config flag allows them), factory registration, and that the
Gemini/Groq defaults are unchanged.
"""

import json
from decimal import Decimal
from typing import Any
from unittest.mock import MagicMock, patch

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.core.http_client import build_http_client
from app.modules.m7_explain_verify import api as m7_api
from app.modules.m7_explain_verify.adapters.adapter_factory import (
    build_default_llm_adapter,
)
from app.modules.m7_explain_verify.adapters.failover_llm_adapter import (
    FailoverLlmAdapter,
)
from app.modules.m7_explain_verify.adapters.llm_adapter import (
    LlmPrompt,
    LlmProviderError,
)
from app.modules.m7_explain_verify.adapters.local_llm_adapter import LocalLlmAdapter
from app.modules.m7_explain_verify.adapters.local_llm_config import (
    LocalLlmSettings,
    load_local_llm_settings,
    parse_local_llm_settings,
    validate_local_base_url,
)
from app.modules.m7_explain_verify.adapters.provider_config import (
    load_llm_settings,
    parse_llm_settings,
)
from app.modules.m7_explain_verify.domain.verifier import verify_statements
from tests.unit.m6_evidence.example_inputs import make_evidence, make_finding

pytestmark = pytest.mark.unit

LOCAL_KEY = "test-local-key"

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


def _providers_raw(primary: str = "local", backup: str = "groq") -> dict[str, Any]:
    return {
        "llm": {
            "primary": primary,
            "backup": backup,
            "total_budget_seconds": 15,
            "max_output_tokens": 2048,
            "temperature": 0.2,
            "daily_call_quota": 500,
            "max_concurrent_calls": 4,
            "gemini": {
                "model": "gemini-test",
                "timeout_seconds": 7,
                "base_url": "https://generativelanguage.googleapis.com/v1beta",
            },
            "groq": {
                "model": "groq-test",
                "timeout_seconds": 8,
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


def _local_raw(**overrides: Any) -> dict[str, Any]:
    section: dict[str, Any] = {
        "enabled": True,
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "test-local-model",
        "timeout_seconds": 30,
        "total_budget_seconds": 45,
        "max_output_tokens": 321,
        "temperature": 0.1,
        "max_concurrent_calls": 1,
        "allow_non_local": False,
        "request_json_object": True,
    }
    section.update(overrides)
    return {"local": section}


def _prompt(question: str | None = "What is the net margin?") -> LlmPrompt:
    return LlmPrompt(
        subject="analysis report for company comp-test",
        question=question,
        evidence=[make_evidence(result="0.120000")],
        findings=[make_finding("RULE-001", triggered=True, result="0.500000")],
    )


def _client(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _local_body(statements: dict[str, Any]) -> dict[str, Any]:
    return {
        "choices": [{"message": {"content": json.dumps(statements)}}],
        "usage": {"prompt_tokens": 500, "completion_tokens": 60},
        "model": "test-local-model",
    }


def _local(
    handler: Any,
    api_key: str = "",
    local_overrides: dict[str, Any] | None = None,
) -> LocalLlmAdapter:
    parsed = parse_llm_settings(_providers_raw(), _local_raw(**(local_overrides or {})))
    return LocalLlmAdapter(parsed, api_key, http_client=_client(handler))


# --- Config parsing and locality -----------------------------------------


def test_shipped_local_config_is_disabled_loopback_and_model_blank() -> None:
    local = load_local_llm_settings()
    assert local is not None
    assert local.enabled is False
    assert local.model == ""
    assert local.allow_non_local is False
    assert validate_local_base_url(local.base_url, allow_non_local=False) == local.base_url


def test_shipped_defaults_still_gemini_groq_without_local() -> None:
    llm = load_llm_settings()
    assert (llm.primary, llm.backup) == ("gemini", "groq")
    assert llm.local is None
    assert "local" not in llm.providers


@pytest.mark.parametrize(
    "base_url",
    [
        "http://127.0.0.1:11434/v1",
        "http://127.0.0.2:8080/v1",
        "http://[::1]:1234/v1",
        "http://localhost:11434/v1",
        "https://localhost:11434/v1",
        "http://model.localhost:11434/v1",
    ],
)
def test_loopback_urls_accepted(base_url: str) -> None:
    assert validate_local_base_url(base_url, allow_non_local=False) == base_url


@pytest.mark.parametrize(
    "base_url",
    [
        "https://api.example.com/v1",
        "http://192.168.1.10:11434/v1",  # LAN is not local
        "http://10.0.0.5:11434/v1",
        "http://my-pc.local:11434/v1",  # mDNS name, never resolved to check
        "https://[2001:db8::1]/v1",
        "http://0.0.0.0:11434/v1",
    ],
)
def test_non_local_urls_rejected_by_default(base_url: str) -> None:
    with pytest.raises(ValueError, match="not a loopback"):
        validate_local_base_url(base_url, allow_non_local=False)
    with pytest.raises(ValueError, match="not a loopback"):
        parse_local_llm_settings(_local_raw(base_url=base_url))


def test_non_local_url_needs_explicit_flag_and_https() -> None:
    allowed = parse_local_llm_settings(
        _local_raw(base_url="https://models.example.com/v1", allow_non_local=True)
    )
    assert allowed is not None and allowed.allow_non_local is True
    with pytest.raises(ValueError, match="must use https"):
        parse_local_llm_settings(
            _local_raw(base_url="http://models.example.com/v1", allow_non_local=True)
        )


@pytest.mark.parametrize(
    "base_url",
    [
        "http://user:pass@127.0.0.1:11434/v1",
        "http://127.0.0.1:11434/v1?key=abc",
        "http://127.0.0.1:11434/v1#frag",
        "ftp://127.0.0.1:11434/v1",
        "127.0.0.1:11434/v1",
        "",
    ],
)
def test_malformed_base_urls_rejected(base_url: str) -> None:
    with pytest.raises(ValueError):
        validate_local_base_url(base_url, allow_non_local=False)


def test_enabled_local_must_name_model_and_sane_limits() -> None:
    with pytest.raises(ValueError, match="must name a model"):
        parse_local_llm_settings(_local_raw(model="  "))
    with pytest.raises(ValueError, match="total_budget"):
        parse_local_llm_settings(_local_raw(timeout_seconds=60, total_budget_seconds=30))
    with pytest.raises(ValueError):
        parse_local_llm_settings(_local_raw(max_output_tokens=0))
    with pytest.raises(ValueError):
        parse_local_llm_settings(_local_raw(enabled="yes"))
    assert parse_local_llm_settings({}) is None


def test_local_named_but_disabled_or_missing_fails_closed() -> None:
    with pytest.raises(ValueError, match="does not enable"):
        parse_llm_settings(_providers_raw(), _local_raw(enabled=False))
    with pytest.raises(ValueError, match="does not enable"):
        parse_llm_settings(_providers_raw(), {})


def test_local_total_budget_widens_failover_budget_only_when_named() -> None:
    with_local = parse_llm_settings(_providers_raw(), _local_raw())
    assert with_local.total_budget_seconds == 45
    assert with_local.provider("local").shadow_input_usd_per_1m == Decimal("0")
    without = parse_llm_settings(_providers_raw(primary="gemini", backup="groq"))
    assert without.total_budget_seconds == 15
    assert without.local is None


# --- Fake-server behaviour (test-only) ------------------------------------


def test_local_normal_answer_uses_config_limits_and_no_key_header() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json=_local_body(GOOD_STATEMENTS))

    draft = _local(handler).explain(_prompt())
    assert [s.kind for s in draft.statements] == ["plain", "number"]
    assert draft.statements[1].value == "0.120000"
    # Evidence went only to the loopback fake server.
    assert seen["url"] == "http://127.0.0.1:11434/v1/chat/completions"
    assert '"result": "0.120000"' in seen["payload"]["messages"][0]["content"]
    assert seen["auth"] is None  # no key configured, none sent
    payload = seen["payload"]
    assert payload["model"] == "test-local-model"
    assert payload["max_tokens"] == 321  # local token limit, not the shared 2048
    assert payload["temperature"] == 0.1
    assert payload["stream"] is False
    assert payload["response_format"] == {"type": "json_object"}
    detail = draft.details[0]
    assert detail.provider == "local"
    assert (detail.input_tokens, detail.output_tokens) == (500, 60)
    assert detail.shadow_cost_usd == Decimal("0")
    assert detail.error is None


def test_local_optional_key_in_header_only_and_json_object_can_be_off() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json=_local_body(GOOD_STATEMENTS))

    adapter = _local(handler, api_key=LOCAL_KEY, local_overrides={"request_json_object": False})
    adapter.explain(_prompt())
    assert seen["auth"] == f"Bearer {LOCAL_KEY}"
    assert LOCAL_KEY not in seen["url"]
    assert "response_format" not in seen["payload"]


def test_local_timeout_is_provider_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(LlmProviderError) as exc_info:
        _local(handler).explain(_prompt())
    assert exc_info.value.provider == "local"
    assert exc_info.value.reason == "timeout"
    assert exc_info.value.details[0].error == "timeout"


def test_local_server_down_is_network_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(LlmProviderError) as exc_info:
        _local(handler).explain(_prompt())
    assert exc_info.value.reason == "network_error"


@pytest.mark.parametrize(
    "body",
    [
        {"choices": []},
        {"choices": [{"message": {"content": ""}}]},
        {"choices": [{"message": {"content": "not json"}}]},
        {"choices": [{"message": {"content": '{"nope": 1}'}}]},
        {"choices": [{"message": {"content": '{"statements": []}'}}]},
        {
            "choices": [{"message": {"content": json.dumps(GOOD_STATEMENTS)}}],
            "usage": {"prompt_tokens": -1, "completion_tokens": 1},
        },
        {"unexpected": True},
    ],
)
def test_local_malformed_response_is_provider_failure(body: dict[str, Any]) -> None:
    adapter = _local(lambda request: httpx.Response(200, json=body))
    with pytest.raises(LlmProviderError) as exc_info:
        adapter.explain(_prompt())
    assert exc_info.value.provider == "local"


def test_local_non_json_body_is_provider_failure() -> None:
    adapter = _local(lambda request: httpx.Response(200, content=b"<html>hello</html>"))
    with pytest.raises(LlmProviderError) as exc_info:
        adapter.explain(_prompt())
    assert exc_info.value.reason == "invalid_json"


def test_local_redirect_is_not_followed_to_remote_host() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(307, headers={"Location": "https://example.com/v1"})

    with pytest.raises(LlmProviderError) as exc_info:
        _local(handler).explain(_prompt())
    assert exc_info.value.reason == "http_307"
    assert calls == ["http://127.0.0.1:11434/v1/chat/completions"]
    # The production client also refuses redirects and proxy env vars.
    client = build_http_client()
    try:
        assert client.follow_redirects is False
    finally:
        client.close()


def test_local_adapter_construction_rejects_remote_settings() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, json=_local_body(GOOD_STATEMENTS))

    remote = LocalLlmSettings(
        enabled=True,
        base_url="https://api.example.com/v1",
        model="test-local-model",
        timeout_seconds=30,
        total_budget_seconds=45,
        max_output_tokens=321,
        temperature=0.1,
    )
    shared = parse_llm_settings(_providers_raw(primary="gemini", backup="groq"))
    with pytest.raises(ValueError, match="not a loopback"):
        LocalLlmAdapter(shared, http_client=_client(handler), local_settings=remote)
    assert calls == []  # evidence never left for a remote host

    disabled = LocalLlmSettings(
        enabled=False,
        base_url="http://127.0.0.1:11434/v1",
        model="test-local-model",
        timeout_seconds=30,
        total_budget_seconds=45,
        max_output_tokens=321,
        temperature=0.1,
    )
    with pytest.raises(ValueError, match="not enabled"):
        LocalLlmAdapter(shared, http_client=_client(handler), local_settings=disabled)


# --- Verifier still guards local drafts -----------------------------------


def _explain_finding(adapter: Any) -> Any:
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    with (
        patch.object(m7_api, "get_company", return_value=MagicMock()),
        patch.object(m7_api, "list_valid_statements", return_value=["stmt"]),
        patch.object(m7_api, "list_latest_findings", return_value=[finding]),
    ):
        return m7_api.explain_finding(MagicMock(), "comp-test", "RULE-001", adapter=adapter)


def test_verifier_blocks_wrong_number_from_local_adapter() -> None:
    tampered = {
        "statements": [
            {
                "kind": "number",
                "text": "The recorded value is 0.990000.",
                "value": "0.990000",
                "evidence_index": 0,
            }
        ]
    }
    adapter = _local(lambda request: httpx.Response(200, json=_local_body(tampered)))
    explanation = _explain_finding(adapter)
    assert explanation.mode == "deterministic_fallback"
    assert "0.990000" not in explanation.answer_text
    assert explanation.claims[0].supported is False


def test_local_correct_number_verifies() -> None:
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
    adapter = _local(lambda request: httpx.Response(200, json=_local_body(matching)))
    explanation = _explain_finding(adapter)
    assert explanation.mode == "llm_verified"
    assert "0.500000" in explanation.answer_text
    assert all(check.supported for check in explanation.claims)


def test_local_no_evidence_plain_text_passes_verifier() -> None:
    statements = {
        "statements": [
            {
                "kind": "plain",
                "text": "That figure is not available from the verified evidence.",
            }
        ]
    }
    adapter = _local(lambda request: httpx.Response(200, json=_local_body(statements)))
    prompt = LlmPrompt(subject="local check", question="What is the margin?", evidence=[])
    draft = adapter.explain(prompt)
    checks = verify_statements(draft.statements, [], [])
    assert [check.supported for check in checks] == [True]


def test_local_no_evidence_invented_number_blocked_by_verifier() -> None:
    statements = {
        "statements": [
            {
                "kind": "number",
                "text": "The recorded value is 0.990000.",
                "value": "0.990000",
                "evidence_index": 0,
            }
        ]
    }
    adapter = _local(lambda request: httpx.Response(200, json=_local_body(statements)))
    prompt = LlmPrompt(subject="local check", question="What is the margin?", evidence=[])
    draft = adapter.explain(prompt)
    checks = verify_statements(draft.statements, [], [])
    assert [check.supported for check in checks] == [False]


# --- Factory registration --------------------------------------------------


def test_factory_local_alone_needs_no_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(""))
    monkeypatch.setattr(settings, "groq_api_key", SecretStr(""))
    monkeypatch.setattr(settings, "local_server_api_key", SecretStr(""))
    parsed = parse_llm_settings(_providers_raw(primary="local", backup=""), _local_raw())
    client = _client(lambda request: httpx.Response(200, json=_local_body(GOOD_STATEMENTS)))
    adapter = build_default_llm_adapter(parsed, http_client=client)
    assert isinstance(adapter, LocalLlmAdapter)
    assert adapter.explain(_prompt()).statements[1].value == "0.120000"


def test_factory_local_primary_fails_over_to_groq(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(""))
    monkeypatch.setattr(settings, "groq_api_key", SecretStr("test-groq-key"))
    monkeypatch.setattr(settings, "local_server_api_key", SecretStr(""))
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        if request.url.host == "127.0.0.1":
            return httpx.Response(500, json={})
        return httpx.Response(200, json=_local_body(GOOD_STATEMENTS))

    parsed = parse_llm_settings(_providers_raw(), _local_raw())
    adapter = build_default_llm_adapter(parsed, http_client=_client(handler))
    assert isinstance(adapter, FailoverLlmAdapter)
    draft = adapter.explain(_prompt())
    assert calls == ["127.0.0.1", "api.groq.com"]
    assert [d.provider for d in draft.details] == ["local", "groq"]
    assert draft.statements[1].value == "0.120000"
