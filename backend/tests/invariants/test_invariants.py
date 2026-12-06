"""Placeholder invariant tests. Each one names the future module that will make it pass.

These tests are skipped for now, with a reason. A skip is reported, not hidden.
"""

import pytest

pytestmark = pytest.mark.invariant


@pytest.mark.skip(reason="M7 not built yet: claim verifier blocks LLM numbers with no Evidence")
def test_llm_number_without_evidence_is_blocked() -> None:
    """An LLM number with no Evidence record is blocked (M7)."""
    raise AssertionError("placeholder only")


@pytest.mark.skip(reason="M4 not built yet: risk rules must return their evidence")
def test_every_risk_rule_returns_its_evidence() -> None:
    """Every risk rule returns its evidence (M4)."""
    raise AssertionError("placeholder only")


@pytest.mark.skip(reason="M3 not built yet: metrics with missing inputs")
def test_metric_with_missing_input_returns_not_available() -> None:
    """A metric with missing input returns 'not available', never a guess (M3)."""
    raise AssertionError("placeholder only")


@pytest.mark.skip(reason="M11 not built yet: login gate for saved work")
def test_saved_analysis_without_login_is_rejected() -> None:
    """A saved analysis or assistant history request without login is rejected (M11)."""
    raise AssertionError("placeholder only")


@pytest.mark.skip(reason="M5 not built yet: peer comparison never ranks")
def test_peer_comparison_never_returns_a_ranking() -> None:
    """A peer comparison never returns a ranking or a 'best company' (M5)."""
    raise AssertionError("placeholder only")
