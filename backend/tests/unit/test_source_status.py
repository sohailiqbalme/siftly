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
