"""Unit tests for the M8 answer templates (FR-17, M8-06)."""

from decimal import Decimal

import pytest

from app.modules.m8_assistant.domain import templates
from tests.unit.m6_evidence.example_inputs import (
    make_finding,
    make_metric,
    make_peer_metric,
)

pytestmark = pytest.mark.unit


def test_metric_line_names_metric_period_formula_and_source() -> None:
    """Metric value + citation lines cite all parts (M8-02, M8-06).

    The value line is a number statement (only the plain form of the
    verified value is numeric in it); formula and source travel in the
    separate citation line. No metric code is shown.
    """
    result = make_metric("MET-005", Decimal("0.120000"))
    line = templates.metric_value_line("en", result)
    assert "Net margin" in line
    assert "MET-005" not in line
    assert "30 September 2024" in line
    assert "12.0%" in line
    citation = templates.metric_citation_line("en", result)
    assert "test formula" in citation
    assert "SEC_EDGAR" in citation
    assert "accn-2024" not in citation


def test_urdu_metric_line_keeps_numbers_and_sources_unchanged() -> None:
    """Urdu lines keep the plain figure, formula and source name (FR-17)."""
    result = make_metric("MET-005", Decimal("0.120000"))
    line = templates.metric_value_line("ur", result)
    assert "12.0%" in line
    assert "خالص منافع کا تناسب" in line
    assert "30 ستمبر 2024" in line
    assert "برائے" in line
    citation = templates.metric_citation_line("ur", result)
    assert "test formula" in citation
    assert "SEC_EDGAR" in citation
    assert "accn-2024" not in citation


def test_metric_unavailable_line_carries_the_reason() -> None:
    """A metric with no value explains why in plain words, never the raw reason."""
    result = make_metric(
        "MET-020",
        None,
        status="insufficient_data",
        reason="missing input 'share_price' (no stored price bar) for MET-020",
    )
    line = templates.metric_unavailable_line("en", result)
    assert "not available — no price source is connected yet" in line
    assert "share_price" not in line
    assert "MET-020" not in line
    assert "دستیاب نہیں" in templates.metric_unavailable_line("ur", result)


def test_not_available_text_with_and_without_reason() -> None:
    """The not-available text adds the reason only when given (M8-02)."""
    assert templates.not_available_text("en") == (
        "No verified evidence is available for this question."
    )
    assert "some reason" in templates.not_available_text("en", "some reason")
    assert "اس سوال کے لیے تصدیق شدہ شواہد دستیاب نہیں ہیں" in templates.not_available_text("ur")


def test_urdu_decline_is_drafted_and_english_comes_from_m7() -> None:
    """The Urdu decline is drafted here; English declines stay in M7 (M8-03, M8-06)."""
    urdu = templates.decline_text("ur")
    assert "خرید" in urdu
    assert "فروخت" in urdu
    with pytest.raises(ValueError, match="M7 scope guard"):
        templates.decline_text("en")


def test_comparison_line_shows_target_median_and_range() -> None:
    """Comparison lines cite target, median and range, one figure each (M8-02)."""
    comparison = make_peer_metric("MET-005")
    target = make_metric("MET-005", Decimal("0.120000"))
    assert "12.0%" in templates.comparison_target_line("en", comparison, target)
    assert "peer median" in templates.comparison_median_line("en", comparison, "ratio")
    assert "10.0%" in templates.comparison_median_line("en", comparison, "ratio")
    assert "range minimum" in templates.comparison_min_line("en", comparison, "ratio")
    assert "6.0%" in templates.comparison_min_line("en", comparison, "ratio")
    assert "range maximum" in templates.comparison_max_line("en", comparison, "ratio")
    assert "20.0%" in templates.comparison_max_line("en", comparison, "ratio")
    urdu = templates.comparison_target_line("ur", comparison, target)
    assert "12.0%" in urdu
    assert "SEC_EDGAR" in templates.comparison_citation_line("ur", comparison)


def test_comparison_unavailable_line() -> None:
    """A not-comparable comparison says so with its reason (M8-02)."""
    comparison = make_peer_metric("MET-005", status="not_comparable")
    assert "not comparable" in templates.comparison_unavailable_text(
        "en", comparison.name, comparison.metric_id, comparison.reason
    )
    assert "موازنہ ممکن نہیں" in templates.comparison_unavailable_text(
        "ur", comparison.name, comparison.metric_id, comparison.reason
    )


def test_finding_line_cites_rule_reason_and_evidence() -> None:
    """A finding line is plain words: no rule code, no raw reason (M8-02)."""
    finding = make_finding("RULE-001", triggered=True)
    line = templates.finding_line("en", finding)
    assert "liquidity finding was raised" in line
    assert "RULE-001" not in line
    assert finding.reason not in line
    assert "نقد دستیابی" in templates.finding_line("ur", finding)


def test_unknown_language_fails_closed() -> None:
    """An unsupported language raises instead of rendering in English (M8-06)."""
    with pytest.raises(ValueError, match="Unsupported language"):
        templates.not_available_text("fr")


def test_unknown_template_key_raises_value_error_naming_the_key() -> None:
    """An unknown template key raises ValueError, not a bare KeyError (m-P31)."""
    with pytest.raises(ValueError, match="Unknown template: no_such_key"):
        templates._text("en", "no_such_key")
