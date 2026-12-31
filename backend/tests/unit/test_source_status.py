# core — unit tests for configured-source status, price state (issue 6).
"""The primary price provider is TBD: health must say none, configured,
or error explicitly instead of collapsing every unusable selection
into one bare ``configured: false``. No provider is picked here."""

import pytest

from app.core.source_status import PriceSourceStatus, build_sources_status

pytestmark = pytest.mark.unit


def _price(
    price_provider: str, *, twelve_data: bool = False, massive: bool = False
) -> PriceSourceStatus:
    """Build the price slice of the sources status for one selection."""
    return build_sources_status(
        sec_user_agent="FYP test contact",
        price_provider=price_provider,
        twelve_data_key_present=twelve_data,
        massive_key_present=massive,
        bea_key_present=False,
        gemini_key_present=False,
        groq_key_present=False,
        providers_config=None,
    ).price


def test_price_state_none_when_no_provider_selected() -> None:
    """The shipped TBD state: none selected, not configured, reason named."""
    for selection in ("none", "", "  NONE  "):
        price = _price(selection, twelve_data=True, massive=True)
        assert price.state == "none"
        assert price.configured is False
        assert price.provider is None
        assert price.reason == "no_price_provider_selected"


def test_price_state_configured_only_with_the_selected_providers_key() -> None:
    """A known provider plus its own key is the only configured state."""
    price = _price("twelve_data", twelve_data=True)
    assert price.state == "configured"
    assert price.configured is True
    assert price.provider == "twelve_data"
    assert price.reason == "price_provider_configured"
    # The other provider's key does not configure the selected one.
    assert _price("twelve_data", massive=True).state == "error"
    assert _price("massive", massive=True).state == "configured"


def test_price_state_error_when_selected_provider_key_missing() -> None:
    """Selected but keyless is an error state, distinct from none."""
    price = _price("massive")
    assert price.state == "error"
    assert price.configured is False
    assert price.provider == "massive"
    assert price.reason == "price_provider_key_missing"


def test_price_state_error_for_unknown_provider_without_echoing_it() -> None:
    """An unknown selection fails closed: error, no fallback, no echo."""
    price = _price("some-unknown-provider", twelve_data=True, massive=True)
    assert price.state == "error"
    assert price.configured is False
    assert price.provider is None
    assert price.reason == "unknown_price_provider"


def test_local_llm_in_health_status() -> None:
    """AUD-048j: local flag reported; it alone can configure the llm card."""
    base = dict(
        sec_user_agent="FYP test contact",
        price_provider="none",
        twelve_data_key_present=False,
        massive_key_present=False,
        bea_key_present=False,
        gemini_key_present=False,
        groq_key_present=False,
        providers_config=None,
    )
    off = build_sources_status(**base).llm  # type: ignore[arg-type]
    assert off.local is False
    assert off.configured is False
    on = build_sources_status(**base, local_llm_configured=True).llm  # type: ignore[arg-type]
    assert on.local is True
    assert on.gemini is False and on.groq is False
    assert on.configured is True


def test_local_llm_configured_requires_selection_and_enabled_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AUD-048j: selected in providers.yaml AND enabled+model in llm.yaml."""
    from app.modules.m7_explain_verify import api as m7_api

    local_section = {
        "enabled": True,
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "test-model",
        "timeout_seconds": 60,
        "total_budget_seconds": 75,
        "max_output_tokens": 1024,
        "temperature": 0.2,
    }

    def fake_config(providers_llm: dict[str, object], local: dict[str, object]) -> object:
        def _load(filename: str) -> dict[str, object]:
            return {"llm": providers_llm} if filename == "providers.yaml" else {"local": local}

        return _load

    # Enabled but not selected: not used, so not configured.
    monkeypatch.setattr(
        m7_api,
        "load_domain_config",
        fake_config({"primary": "gemini", "backup": "groq"}, local_section),
    )
    assert m7_api.local_llm_configured() is False
    # Selected and enabled with a model: configured.
    monkeypatch.setattr(
        m7_api,
        "load_domain_config",
        fake_config({"primary": "local", "backup": "groq"}, local_section),
    )
    assert m7_api.local_llm_configured() is True
    # Selected but disabled / model-less / non-loopback: fail closed.
    for bad in (
        {**local_section, "enabled": False},
        {**local_section, "model": ""},
        {**local_section, "base_url": "http://example.com/v1"},
    ):
        monkeypatch.setattr(
            m7_api,
            "load_domain_config",
            fake_config({"primary": "local", "backup": "groq"}, bad),
        )
        assert m7_api.local_llm_configured() is False
