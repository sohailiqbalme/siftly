"""Plain display formatter tests: percent/currency/ratio/score forms.

The formatter is display-only and deterministic; these tests pin the
exact strings, including negative, zero, huge and tiny values, because
the claim verifier accepts a displayed figure only when it matches one
of these canonical forms of the evidence value.
"""

from decimal import Decimal

import pytest

from app.core.plain_format import (
    DisplayContext,
    canonical_display_forms,
    format_currency,
    format_metric_value,
    format_percent,
    format_plain_number,
    format_ratio,
    format_score,
    normalize_display_form,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0.678", "67.8%"),
        ("0.120000", "12.0%"),
        ("0", "0.0%"),
        ("-0.032", "-3.2%"),
        ("1.159391", "115.9%"),
        ("15.9", "1,590.0%"),
        ("0.0004", "0.04%"),  # tiny: gains places instead of showing 0.0%
        ("-0.00004", "-0.004%"),
        ("0.0000001", "0.0000%"),  # below the 4-place cap: honest zero form
    ],
)
def test_format_percent(value: str, expected: str) -> None:
    assert format_percent(Decimal(value)) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0.178", "+17.8%"),
        ("-0.05", "-5.0%"),
        ("0", "0.0%"),  # no sign on a zero change
        ("0.00001", "+0.001%"),
    ],
)
def test_format_percent_signed(value: str, expected: str) -> None:
    assert format_percent(Decimal(value), signed=True) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1.22", "1.22×"),
        ("1.215", "1.22×"),  # half-up, deterministic
        ("0.5", "0.50×"),
        ("0", "0.00×"),
        ("-1.5", "-1.50×"),
        ("1234.5", "1,234.50×"),
        ("0.0012", "0.001×"),  # tiny: gains a place instead of 0.00×
    ],
)
def test_format_ratio(value: str, expected: str) -> None:
    assert format_ratio(Decimal(value)) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("19300000000", "≈ $19.3 billion"),
        ("-1200000", "≈ -$1.2 million"),
        ("850", "$850"),
        ("0", "$0"),
        ("850.25", "$850.25"),
        ("19300", "≈ $19.3 thousand"),
        ("999999", "≈ $1.0 million"),  # rounding promotes past 1000.0 thousand
        ("2500000000000", "≈ $2.5 trillion"),
        ("-0.5", "-$0.50"),
    ],
)
def test_format_currency_usd(value: str, expected: str) -> None:
    assert format_currency(Decimal(value)) == expected


def test_format_currency_other_currencies_keep_their_code() -> None:
    """No guessed symbol: an unlisted currency shows its code."""
    assert format_currency(Decimal("19300000000"), "PKR") == "≈ PKR 19.3 billion"
    assert format_currency(Decimal("500"), "EUR") == "€500"


def test_format_currency_urdu_scale_words() -> None:
    assert format_currency(Decimal("19300000000"), "USD", "ur") == "≈ $19.3 ارب"
    assert format_currency(Decimal("-1200000"), "USD", "ur") == "≈ -$1.2 ملین"


@pytest.mark.parametrize(
    ("value", "expected"),
    [("8", "8 of 9"), ("0", "0 of 9"), ("9", "9 of 9")],
)
def test_format_score(value: str, expected: str) -> None:
    assert format_score(Decimal(value)) == expected


def test_format_score_urdu() -> None:
    assert format_score(Decimal("8"), 9, "ur") == "9 میں سے 8"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("8", "8"),
        ("2.8512", "2.85"),
        ("1234567", "1,234,567"),
        ("0.5", "0.50"),
        ("-3", "-3"),
        ("0", "0"),
    ],
)
def test_format_plain_number(value: str, expected: str) -> None:
    assert format_plain_number(Decimal(value)) == expected


@pytest.mark.parametrize(
    ("metric_id", "unit", "value", "expected"),
    [
        ("MET-001", "ratio", "0.178", "+17.8%"),  # growth is signed
        ("MET-002", "ratio", "-0.05", "-5.0%"),
        ("MET-003", "ratio", "0.678", "67.8%"),  # margins are levels
        ("MET-009", "x", "1.22", "1.22×"),
        ("MET-014", "USD", "19300000000", "≈ $19.3 billion"),
        ("MET-024", "points", "8", "8 of 9"),
        ("MET-025", "points", "2.8512", "2.85"),
        ("MET-999", "unknown", "1.5", "1.50"),  # unknown unit: plain, never guessed
    ],
)
def test_format_metric_value(metric_id: str, unit: str, value: str, expected: str) -> None:
    assert format_metric_value(metric_id, unit, Decimal(value)) == expected


def test_canonical_forms_trace_only_the_exact_value() -> None:
    """12.0% traces to a 0.12 margin; 12% and 12.1% do not."""
    forms = canonical_display_forms(
        Decimal("0.120000"), DisplayContext(metric_id="MET-005", unit="ratio")
    )
    assert "12.0%" in forms
    assert "12%" not in forms
    assert "12.1%" not in forms
    assert "0.12" in forms
    # The same value in another family never traces (judge probes).
    assert "0.12×" not in forms
    assert "$0.12" not in forms
    assert "+12.0%" not in forms  # a margin is a level, no invented sign


def test_canonical_forms_for_compact_currency_and_score() -> None:
    cash = canonical_display_forms(
        Decimal("19300000000"), DisplayContext(metric_id="MET-014", unit="USD")
    )
    assert "≈ $19.3 billion" in cash
    assert "≈ USD 19.3 billion" in cash
    assert "≈ $19.4 billion" not in cash
    # Wrong currency and bare amount never trace (judge probes).
    assert "≈ €19.3 billion" not in cash
    assert "≈ £19.3 billion" not in cash
    assert "19.3 billion" not in cash
    assert "$19.3 billion" not in cash  # compact money carries the ≈ mark
    score = canonical_display_forms(
        Decimal("8"), DisplayContext(metric_id="MET-024", unit="points")
    )
    assert "8 of 9" in score
    assert "9 of 9" not in score
    assert "9 میں سے 8" in score
    assert "800.0%" not in score  # a score is not a percent (judge probe)


def test_canonical_forms_without_context_are_plain_only() -> None:
    """A bare value traces plainly only — no invented unit or currency."""
    assert canonical_display_forms(Decimal("19300000000")) == frozenset({"19300000000"})
    assert canonical_display_forms(Decimal("0.120000")) == frozenset({"0.12"})
    assert canonical_display_forms(Decimal("8")) == frozenset({"8"})


def test_canonical_forms_statement_currency_wins_over_unit_code() -> None:
    forms = canonical_display_forms(
        Decimal("19300000000"),
        DisplayContext(metric_id="MET-014", unit="USD", currency="PKR"),
    )
    assert "≈ PKR 19.3 billion" in forms
    assert "≈ $19.3 billion" not in forms


def test_canonical_forms_growth_keeps_its_sign() -> None:
    forms = canonical_display_forms(
        Decimal("0.178000"), DisplayContext(metric_id="MET-001", unit="ratio")
    )
    assert "+17.8%" in forms
    assert "17.8%" not in forms


def test_normalize_display_form() -> None:
    assert normalize_display_form("≈  $19.3  billion") == "≈ $19.3 billion"
    assert normalize_display_form("1,234.50×") == "1234.50×"
    assert normalize_display_form("۱۲٫۰٪") == "12.0%"
