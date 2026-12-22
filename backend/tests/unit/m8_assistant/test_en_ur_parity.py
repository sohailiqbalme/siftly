"""EN/UR parity tests for assistant answer templates (FR-17).

Wherever the English line names the period end, the Urdu line names
it too — for every metric, computed and unavailable, and for reported
line items. The Urdu lines are also run through the claim verifier:
a template the verifier blocks falls back to an English figure with
no date, which is exactly the parity failure these tests pin down
(the Urdu Piotroski score line was blocked that way).
"""

from datetime import date
from decimal import Decimal

import pytest

from app.core.plain_format import plain_date
from app.modules.m7_explain_verify.api import verify_statements
from app.modules.m8_assistant.domain import draft_builder, templates
from app.modules.m8_assistant.domain.line_items import LINE_ITEMS, line_item
from tests.unit.m6_evidence.example_inputs import make_metric

pytestmark = pytest.mark.unit

PERIOD_END = date(2024, 6, 30)

# Registry unit per metric (currency metrics carry the statement code).
_UNITS: dict[str, str] = {
    **{f"MET-{number:03d}": "ratio" for number in (1, 2, 3, 4, 5, 6, 7, 8, 16, 23, 26)},
    **{f"MET-{number:03d}": "x" for number in (9, 10, 11, 12, 13, 17, 18, 19, 20, 21, 22)},
    "MET-014": "USD",
    "MET-015": "USD",
    "MET-024": "points",
    "MET-025": "points",
}

_VALUES: dict[str, Decimal] = {
    "ratio": Decimal("0.2397"),
    "x": Decimal("1.1107"),
    "USD": Decimal("118254000000"),
    "points": Decimal("5"),
}


@pytest.mark.parametrize("metric_id", sorted(_UNITS))
def test_metric_value_line_names_period_in_both_languages(metric_id: str) -> None:
    """Computed metric lines carry the period end in English and Urdu."""
    unit = _UNITS[metric_id]
    result = make_metric(metric_id, _VALUES[unit], unit=unit, period_end=PERIOD_END)
    english = templates.metric_value_line("en", result)
    urdu = templates.metric_value_line("ur", result)
    assert plain_date(PERIOD_END, "en") in english
    assert plain_date(PERIOD_END, "ur") in urdu


@pytest.mark.parametrize("metric_id", sorted(_UNITS))
def test_metric_unavailable_line_names_period_in_both_languages(metric_id: str) -> None:
    """Unavailable metric lines carry the period end in English and Urdu."""
    result = make_metric(
        metric_id,
        None,
        unit=_UNITS[metric_id],
        period_end=PERIOD_END,
        status="insufficient_data",
        reason="missing input",
    )
    assert plain_date(PERIOD_END, "en") in templates.metric_unavailable_line("en", result)
    assert plain_date(PERIOD_END, "ur") in templates.metric_unavailable_line("ur", result)


@pytest.mark.parametrize("metric_id", sorted(_UNITS))
def test_urdu_metric_draft_passes_the_verifier_with_its_date(metric_id: str) -> None:
    """No Urdu metric line is blocked into the dateless English fallback."""
    unit = _UNITS[metric_id]
    result = make_metric(metric_id, _VALUES[unit], unit=unit, period_end=PERIOD_END)
    draft = draft_builder.draft_for_metrics("ur", [result])
    verified = verify_statements(
        draft.statements, draft.evidence, draft.findings, list(draft.contexts)
    )
    assert verified.mode == "llm_verified"
    assert plain_date(PERIOD_END, "ur") in verified.answer_text
    assert "Verified figure" not in verified.answer_text


def test_urdu_piotroski_score_keeps_date_and_score() -> None:
    """The Urdu F-Score line shows the score out of nine, with its date."""
    result = make_metric("MET-024", Decimal("5"), unit="points", period_end=PERIOD_END)
    urdu = templates.metric_value_line("ur", result)
    assert "نو میں سے 5" in urdu
    assert plain_date(PERIOD_END, "ur") in urdu
    english = templates.metric_value_line("en", result)
    assert "5 of 9" in english
    assert plain_date(PERIOD_END, "en") in english


@pytest.mark.parametrize("item", LINE_ITEMS, ids=lambda item: item.key)
def test_line_item_value_line_names_period_in_both_languages(item) -> None:  # type: ignore[no-untyped-def]
    """Reported-line answers carry the period end in English and Urdu."""
    value = Decimal("391035000000")
    english = templates.line_item_value_line("en", item, PERIOD_END, value, "USD")
    urdu = templates.line_item_value_line("ur", item, PERIOD_END, value, "USD")
    assert plain_date(PERIOD_END, "en") in english
    assert plain_date(PERIOD_END, "ur") in urdu
    assert item.label_en in english
    assert item.label_ur in urdu


def test_line_item_unavailable_and_correction_exist_in_both_languages() -> None:
    """Abstention and correction wording exists in English and Urdu."""
    item = line_item("gross_profit")
    assert "not available" in templates.line_item_unavailable_line("en", item)
    assert "دستیاب نہیں" in templates.line_item_unavailable_line("ur", item)
    assert "SEC_EDGAR" in templates.line_item_citation_line("en", "SEC_EDGAR")
    assert "SEC_EDGAR" in templates.line_item_citation_line("ur", "SEC_EDGAR")
