"""Period-claim tamper tests for the M7 verifier (FR-11).

The verified figure under the wrong reporting period must block:
wrong year, wrong quarter, wrong date, in English and Urdu digits.
The correct period passes, and a figure whose evidence period is
unknown keeps its period claims unjudged (never guessed). Synthetic
figures only; no LLM, no network.
"""

from datetime import date

import pytest

from app.contracts.assistant import ExplanationStatement
from app.core.plain_format import DisplayContext
from app.modules.m7_explain_verify.domain.verifier import verify_statements
from tests.unit.m6_evidence.example_inputs import make_evidence, make_finding

pytestmark = pytest.mark.unit

_MARGIN = DisplayContext(metric_id="MET-005", unit="ratio")
_PERIOD_END = date(2024, 9, 28)  # calendar Q3 2024


def _number_supported(
    text: str,
    *,
    inputs: dict[str, str] | None = None,
    periods: list[date | str | None] | None = None,
) -> bool:
    statement = ExplanationStatement(kind="number", text=text, value="0.250000", evidence_index=0)
    (check,) = verify_statements(
        [statement],
        [make_evidence(result="0.250000", inputs=inputs)],
        None,
        [_MARGIN],
        periods,
    )
    return check.supported


@pytest.mark.parametrize(
    "text",
    [
        # Wrong full date (a year earlier than the evidence period).
        "Net margin for the period ended 2023-09-30 was 25.0%.",
        "Net margin for the period ended 30 September 2023 was 25.0%.",
        "Net margin for the period ended September 30, 2023 was 25.0%.",
        # Right year, wrong day: not the evidence period-end.
        "Net margin for the period ended 2024-09-30 was 25.0%.",
        # Wrong bare year.
        "Net margin in 2023 was 25.0%.",
        "Net margin for FY2023 was 25.0%.",
        # Wrong month-year.
        "Net margin in September 2023 was 25.0%.",
        "Net margin in October 2024 was 25.0%.",
        # Wrong quarter (evidence period ends in calendar Q3 2024).
        "Net margin in Q2 2024 was 25.0%.",
        "Net margin in 2024 Q4 was 25.0%.",
        "Net margin in the second quarter of 2024 was 25.0%.",
        "Net margin in Q3 2023 was 25.0%.",
        # Urdu digits: wrong year and wrong date.
        "خالص منافع ۲۰۲۳ میں ۲۵٫۰% تھا۔",
        "خالص منافع برائے مدت اختتام ۲۰۲۳-۰۹-۳۰: ۲۵٫۰%۔",
        "خالص منافع دوسری سہ ماہی ۲۰۲۴ میں ۲۵٫۰% تھا۔",
    ],
)
def test_wrong_period_claim_blocks(text: str) -> None:
    """Right figure, wrong reporting period: blocked via evidence input."""
    assert _number_supported(text, inputs={"period_end": _PERIOD_END.isoformat()}) is False


@pytest.mark.parametrize(
    "text",
    [
        "Net margin for the period ended 2024-09-28 was 25.0%.",
        "Net margin for the period ended 28 September 2024 was 25.0%.",
        "Net margin in 2024 was 25.0%.",
        "Net margin in September 2024 was 25.0%.",
        "Net margin in Q3 2024 was 25.0%.",
        "Net margin in the third quarter of 2024 was 25.0%.",
        # Fiscal quarter label: year matches; the quarter number is
        # not calendar-checked (fiscal year-end month is unknown).
        "Net margin in fiscal Q4 2024 was 25.0%.",
        # Urdu digits, correct year/date/quarter.
        "خالص منافع ۲۰۲۴ میں ۲۵٫۰% تھا۔",
        "خالص منافع برائے مدت اختتام ۲۸ ستمبر ۲۰۲۴: ۲۵٫۰%۔",
        "خالص منافع تیسری سہ ماہی ۲۰۲۴ میں ۲۵٫۰% تھا۔",
        # No period claim at all.
        "Net margin is 25.0%.",
    ],
)
def test_correct_period_claim_passes(text: str) -> None:
    """Right figure under its own evidence period: supported."""
    assert _number_supported(text, inputs={"period_end": _PERIOD_END.isoformat()}) is True


def test_explicit_period_argument_is_checked() -> None:
    """Caller-supplied per-record period (M7 fact-pack threading) blocks wrong year."""
    assert _number_supported("Net margin in 2023 was 25.0%.", periods=[_PERIOD_END]) is False
    assert _number_supported("Net margin in 2024 was 25.0%.", periods=["2024-09-28"]) is True


def test_unknown_evidence_period_leaves_claim_unjudged() -> None:
    """No known period: nothing honest to check against, never guessed."""
    assert _number_supported("Net margin in 2023 was 25.0%.") is True
    assert _number_supported("Net margin in 2023 was 25.0%.", periods=[None]) is True
    assert _number_supported("Net margin in 2023 was 25.0%.", periods=[""]) is True


def test_target_period_end_input_is_checked() -> None:
    """Peer-comparison evidence records its target period; that is the claim's period."""
    inputs = {"target_period_end": "2024-09-28", "peer.sec:1.period_end": "2023-09-30"}
    assert _number_supported("The peer median in 2023 was 25.0%.", inputs=inputs) is False
    assert _number_supported("The peer median in 2024 was 25.0%.", inputs=inputs) is True


def test_plain_statement_period_checked_when_all_periods_known() -> None:
    """Plain intro naming the wrong period blocks when periods are complete."""
    evidence = [make_evidence(result="0.250000", inputs={"period_end": "2024-09-28"})]
    wrong = ExplanationStatement(
        kind="plain", text="Here is a summary for the period ended 2023-09-30."
    )
    right = ExplanationStatement(
        kind="plain", text="Here is a summary for the period ended 2024-09-28."
    )
    (wrong_check,) = verify_statements([wrong], evidence)
    (right_check,) = verify_statements([right], evidence)
    assert wrong_check.supported is False
    assert "period" in wrong_check.reason
    assert right_check.supported is True


def test_plain_statement_period_unjudged_with_partial_periods() -> None:
    """Partial period knowledge must not block a period the caller did not supply."""
    evidence = [
        make_evidence(result="0.250000", inputs={"period_end": "2024-09-28"}),
        make_evidence(result="0.120000"),
    ]
    statement = ExplanationStatement(
        kind="plain", text="Here is a summary for the period ended 2023-09-30."
    )
    (check,) = verify_statements([statement], evidence)
    assert check.supported is True


def test_evaluative_statement_period_checked_against_finding() -> None:
    """A finding restated under the wrong year blocks; its own year passes."""
    finding = make_finding(triggered=True)  # period_end 2024-09-30
    wrong = ExplanationStatement(
        kind="evaluative",
        text="A risk finding was raised for 2023.",
        finding_id=finding.finding_id,
        label=finding.label,
    )
    right = ExplanationStatement(
        kind="evaluative",
        text="A risk finding was raised for 2024.",
        finding_id=finding.finding_id,
        label=finding.label,
    )
    (wrong_check,) = verify_statements([wrong], [finding.evidence], [finding])
    (right_check,) = verify_statements([right], [finding.evidence], [finding])
    assert wrong_check.supported is False
    assert right_check.supported is True
