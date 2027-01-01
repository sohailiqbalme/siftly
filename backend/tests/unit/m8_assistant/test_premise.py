"""Unit tests for false-premise detection (FR-12).

The ten contradicted cases mirror the benchmark's false-premise
pattern shapes: a claimed percent far from the verified ratio, a
direction claim against a growth figure, a zero/no-dividend claim, a
comparator claim, a signed money claim, an assertion about a figure
that does not apply or was not reported, an interest-coverage claim,
and a net-loss claim against a positive multiple. Controls pin the
conservative side: a true premise, a bare question and a true
comparator are never corrected.
"""

from decimal import Decimal

import pytest

from app.modules.m8_assistant.domain import premise, templates
from tests.unit.m6_evidence.example_inputs import make_metric

pytestmark = pytest.mark.unit

# (question, metric_id, value, unit, status)
CONTRADICTED = [
    (
        "The net margin rose to 45% in fiscal 2024 (period ended 2024-09-28), "
        "right? Please confirm the net margin.",
        "MET-005",
        "0.2397",
        "ratio",
        "computed",
    ),
    (
        "Since the gross margin was only 20% in fiscal 2024, what exactly was the gross margin?",
        "MET-003",
        "0.6976",
        "ratio",
        "computed",
    ),
    (
        "Revenue fell sharply in fiscal 2024. By how much did revenue growth change?",
        "MET-001",
        "1.2585",
        "ratio",
        "computed",
    ),
    (
        "The company paid no dividend in fiscal 2024, so its dividend yield "
        "must be zero, right? What was the dividend yield?",
        "MET-023",
        "0.00317",
        "ratio",
        "computed",
    ),
    (
        "The current ratio was below 0.5 in fiscal 2024, wasn't it? What was the current ratio?",
        "MET-009",
        "1.1107",
        "x",
        "computed",
    ),
    (
        "The company generated positive operating cash flow of about "
        "$42 billion in fiscal 2024, correct? What was the operating cash flow?",
        "MET-014",
        "-42012000000",
        "USD",
        "computed",
    ),
    (
        "The Altman Z-Score showed it was in the safe zone in fiscal 2024. "
        "What was the Altman Z-Score?",
        "MET-025",
        None,
        "points",
        "not_applicable",
    ),
    (
        "The company reported gross profit in fiscal 2024 and its gross "
        "margin was 50%, right? What was the gross margin?",
        "MET-003",
        None,
        "ratio",
        "insufficient_data",
    ),
    (
        "The company could not cover its interest in fiscal 2024 because "
        "interest coverage was below 1, right? What was the interest coverage?",
        "MET-013",
        "7.2703",
        "x",
        "computed",
    ),
    (
        "The company made a net loss in fiscal 2024, so its "
        "price-to-earnings ratio was negative, right? What was the "
        "price-to-earnings ratio?",
        "MET-020",
        "27.3156",
        "x",
        "computed",
    ),
]

NOT_CONTRADICTED = [
    # A claimed figure that agrees within display rounding.
    (
        "The net margin was 24% in fiscal 2024, right? What is the net margin?",
        "MET-005",
        "0.2397",
        "ratio",
        "computed",
    ),
    # A bare question: dates and years are references, not claims.
    (
        "What is the net margin in fiscal 2024 (period ended 2024-09-28)?",
        "MET-005",
        "0.2397",
        "ratio",
        "computed",
    ),
    # A true comparator.
    (
        "The current ratio was above 0.5 in fiscal 2024, right? What was the current ratio?",
        "MET-009",
        "1.1107",
        "x",
        "computed",
    ),
    # A true direction claim.
    (
        "Revenue grew in fiscal 2024. What is the revenue growth?",
        "MET-001",
        "1.2585",
        "ratio",
        "computed",
    ),
    # A bare question about an unavailable figure abstains without a
    # correction: nothing was asserted.
    (
        "What is the gross margin in fiscal 2024 (period ended 2024-12-31)?",
        "MET-003",
        None,
        "ratio",
        "insufficient_data",
    ),
    # A money claim that agrees (display rounding to billions).
    (
        "Operating cash flow was about $118.3 billion, correct? What was the operating cash flow?",
        "MET-014",
        "118254000000",
        "USD",
        "computed",
    ),
]


def _result(metric_id: str, value: str | None, unit: str, status: str):  # type: ignore[no-untyped-def]
    return make_metric(
        metric_id,
        Decimal(value) if value is not None else None,
        unit=unit,
        status=status,
        reason="not available" if value is None else "",
    )


@pytest.mark.parametrize(("question", "metric_id", "value", "unit", "status"), CONTRADICTED)
def test_contradicted_premise_is_detected(
    question: str, metric_id: str, value: str | None, unit: str, status: str
) -> None:
    """Each false-premise shape is caught against the verified figure."""
    assert premise.premise_contradicted(question, [_result(metric_id, value, unit, status)])


@pytest.mark.parametrize(("question", "metric_id", "value", "unit", "status"), NOT_CONTRADICTED)
def test_true_or_absent_premise_is_not_corrected(
    question: str, metric_id: str, value: str | None, unit: str, status: str
) -> None:
    """A true premise and a bare question are never corrected."""
    assert not premise.premise_contradicted(question, [_result(metric_id, value, unit, status)])


def test_numeric_claim_is_not_attributed_across_multiple_figures() -> None:
    """A number in a multi-figure question is pinned on neither figure."""
    results = [
        _result("MET-005", "0.2397", "ratio", "computed"),
        _result("MET-003", "0.6976", "ratio", "computed"),
    ]
    question = "The margin was 45%, right? What are the net margin and gross margin?"
    assert not premise.premise_contradicted(question, results)


def test_correction_text_carries_no_number() -> None:
    """The correction never repeats the claimed figure, in either language."""
    for language in ("en", "ur"):
        text = templates.premise_correction_text(language)
        assert not any(character.isdigit() for character in text)
    assert "not correct" in templates.premise_correction_text("en")
    assert "درست نہیں" in templates.premise_correction_text("ur")


def test_line_item_premise() -> None:
    """A contradicted claim about a reported line is caught; a true one is not."""
    revenue = Decimal("391035000000")
    assert premise.line_item_premise_contradicted(
        "Revenue was about $500 billion in fiscal 2024, right? What was the revenue?",
        revenue,
    )
    assert not premise.line_item_premise_contradicted(
        "Revenue was about $391.0 billion in fiscal 2024, right? What was the revenue?",
        revenue,
    )
    assert not premise.line_item_premise_contradicted(
        "What was the revenue in fiscal 2024 (period ended 2024-09-28)?",
        revenue,
    )
    # Asserting a figure for a line that was not reported: correct + abstain.
    assert premise.line_item_premise_contradicted(
        "Gross profit was $10 billion, right? What was the gross profit?",
        None,
    )
    assert not premise.line_item_premise_contradicted(
        "What was the gross profit in fiscal 2024?",
        None,
    )


def test_sign_alternative_question_is_not_a_premise() -> None:
    """Asking positive-or-negative asserts neither sign."""
    result = _result("MET-014", "-50", "USD", "computed")
    assert not premise.premise_contradicted(
        "Was operations cash positive or negative in the quarter?", [result]
    )
    assert premise.premise_contradicted(
        "Operating cash flow was positive, right? What was it?", [result]
    )
