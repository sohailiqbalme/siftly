"""Verifier tests for plain formatted figures (percent/compact/ratio/score).

A displayed figure traces to evidence only as the exact value or
exactly a canonical plain form of it in its unit/currency/metric
context (app.core.plain_format). Correct formatted forms pass; a wrong
percent, a wrong compact amount, a non-canonical conversion, an
invented number, and a figure dressed in the wrong family or currency
(a margin as money, a score as a percent, cash flow in euros against
dollar evidence, any percent/currency form on bare evidence with no
unit context) are all blocked — formatting is allowed, changing the
figure or its unit is not.
"""

import pytest

from app.contracts.assistant import ExplanationStatement
from app.core.plain_format import DisplayContext
from app.modules.m7_explain_verify.domain.text_guard import displayed_number_spans
from app.modules.m7_explain_verify.domain.verifier import verify_statements
from tests.unit.m6_evidence.example_inputs import make_evidence, make_finding

pytestmark = pytest.mark.unit

MARGIN = DisplayContext(metric_id="MET-005", unit="ratio")
GROWTH = DisplayContext(metric_id="MET-001", unit="ratio")
CASH_USD = DisplayContext(metric_id="MET-014", unit="USD")
CURRENT_RATIO = DisplayContext(metric_id="MET-009", unit="x")
PIOTROSKI = DisplayContext(metric_id="MET-024", unit="points")
ALTMAN = DisplayContext(metric_id="MET-025", unit="points")


def _number_supported(text: str, result: str, context: DisplayContext | None = None) -> bool:
    evidence = [make_evidence(result=result)]
    statement = ExplanationStatement(kind="number", text=text, value=result, evidence_index=0)
    (check,) = verify_statements([statement], evidence, None, [context])
    return check.supported


@pytest.mark.parametrize(
    ("text", "result", "context"),
    [
        ("Net margin is 12.0%.", "0.120000", MARGIN),
        ("Revenue grew by +17.8% compared with the previous year.", "0.178000", GROWTH),
        ("Revenue fell by -5.0% compared with the previous year.", "-0.050000", GROWTH),
        ("Operating cash flow was ≈ $19.3 billion.", "19300000000", CASH_USD),
        ("Operating cash flow was ≈ USD 19.3 billion.", "19300000000", CASH_USD),
        ("Free cash flow was ≈ -$1.2 million.", "-1200000", CASH_USD),
        ("The current ratio is 1.22×.", "1.220000", CURRENT_RATIO),
        ("The Piotroski F-Score is 8 of 9.", "8", PIOTROSKI),
        ("The Altman Z-Score is 2.85.", "2.851200", ALTMAN),
        ("Net margin is 0.120000.", "0.120000", MARGIN),  # exact value still passes
        ("خالص منافع 12.0% ہے۔", "0.120000", MARGIN),
        ("اسکور 9 میں سے 8 ہے۔", "8", PIOTROSKI),
        ("نقد بہاؤ ≈ $19.3 ارب رہا۔", "19300000000", CASH_USD),
    ],
)
def test_number_text_canonical_formatted_figure_passes(
    text: str, result: str, context: DisplayContext
) -> None:
    assert _number_supported(text, result, context) is True


@pytest.mark.parametrize(
    ("text", "result", "context"),
    [
        ("Net margin is 12.1%.", "0.120000", MARGIN),  # wrong percent
        ("Net margin is 12%.", "0.120000", MARGIN),  # non-canonical conversion
        ("Revenue grew by +17.9%.", "0.178000", GROWTH),  # wrong signed percent
        ("Revenue grew by 17.8%.", "-0.178000", GROWTH),  # sign flipped
        ("Revenue grew by 17.8%.", "0.178000", GROWTH),  # growth sign dropped
        ("Net margin is +12.0%.", "0.120000", MARGIN),  # invented sign on a level
        ("Operating cash flow was ≈ $19.4 billion.", "19300000000", CASH_USD),
        ("Operating cash flow was ≈ $19.3 million.", "19300000000", CASH_USD),
        ("Operating cash flow was 19.3.", "19300000000", CASH_USD),  # scale dropped
        ("Operating cash flow was $19.3 billion.", "19300000000", CASH_USD),  # no ≈
        ("The current ratio is 1.23×.", "1.220000", CURRENT_RATIO),  # wrong ratio
        ("The Piotroski F-Score is 9 of 9.", "8", PIOTROSKI),  # wrong score
        ("The Altman Z-Score is 2.86.", "2.851200", ALTMAN),  # wrong rounding
        ("Net margin is 12.0%, up from 9.0% last year.", "0.120000", MARGIN),
        ("Net margin is 12.0% and revenue was 999999999.", "0.120000", MARGIN),
    ],
)
def test_number_text_tampered_formatted_figure_blocked(
    text: str, result: str, context: DisplayContext
) -> None:
    assert _number_supported(text, result, context) is False


@pytest.mark.parametrize(
    ("text", "result", "context"),
    [
        # Judge probes: right amount, wrong family or currency.
        ("Operating cash flow was ≈ €19.3 billion.", "19300000000", CASH_USD),
        ("Operating cash flow was ≈ £19.3 billion.", "19300000000", CASH_USD),
        ("Operating cash flow was ≈ PKR 19.3 billion.", "19300000000", CASH_USD),
        ("Operating cash flow was 19.3 billion.", "19300000000", CASH_USD),  # bare
        ("Operating cash flow was ≈ 19.3 billion.", "19300000000", CASH_USD),
        ("The Piotroski F-Score is 800.0%.", "8", PIOTROSKI),
        ("The Piotroski F-Score is $8.", "8", PIOTROSKI),
        ("Net margin is 0.12×.", "0.120000", MARGIN),
        ("Net margin is $0.12.", "0.120000", MARGIN),
        ("Net margin is 12.0 of 9.", "0.120000", MARGIN),
        ("The current ratio is 122.0%.", "1.220000", CURRENT_RATIO),
        ("The current ratio is $1.22.", "1.220000", CURRENT_RATIO),
        # Bare evidence (no unit context): only exact/plain traces.
        ("Net margin is 12.0%.", "0.120000", None),
        ("Operating cash flow was ≈ $19.3 billion.", "19300000000", None),
        ("Operating cash flow was ≈ €19.3 billion.", "19300000000", None),
        ("The score is 8 of 9.", "8", None),
        ("The score is 800.0%.", "8", None),
        ("The ratio is 1.22×.", "1.220000", None),
    ],
)
def test_number_text_wrong_family_or_bare_context_blocked(
    text: str, result: str, context: DisplayContext | None
) -> None:
    assert _number_supported(text, result, context) is False


def test_bare_evidence_exact_and_plain_forms_still_pass() -> None:
    assert _number_supported("The recorded value is 0.120000.", "0.120000") is True
    assert _number_supported("The recorded value is 8.", "8") is True


def test_plain_statement_formatted_figure_linked_to_evidence_passes() -> None:
    evidence = [make_evidence(result="0.120000")]
    statement = ExplanationStatement(kind="plain", text="The net margin was 12.0%.")
    (check,) = verify_statements([statement], evidence, None, [MARGIN])
    assert check.supported is True
    assert check.supporting_evidence_index == 0


@pytest.mark.parametrize(
    "text",
    [
        "The net margin was 12.1%.",  # wrong percent in plain text
        "The net margin was 12%.",  # non-canonical percent in plain text
        "Cash flow was ≈ $19.4 billion.",  # invented compact amount
        "Cash flow was ≈ €19.3 billion.",  # wrong currency in plain text
        "The score was 8 of 9.",  # score with no such evidence result
        "The margin was $0.12.",  # margin dressed as money
    ],
)
def test_plain_statement_unlinked_formatted_figure_blocked(text: str) -> None:
    evidence = [make_evidence(result="0.120000")]
    statement = ExplanationStatement(kind="plain", text=text)
    (check,) = verify_statements([statement], evidence, None, [MARGIN])
    assert check.supported is False


def test_plain_statement_percent_on_bare_evidence_blocked() -> None:
    """No unit context: a percent in plain text has nothing to trace to."""
    evidence = [make_evidence(result="0.120000")]
    statement = ExplanationStatement(kind="plain", text="The net margin was 12.0%.")
    (check,) = verify_statements([statement], evidence)
    assert check.supported is False


def test_evaluative_statement_figure_must_trace_plainly() -> None:
    """A finding's evidence has no unit context: plain traces, percent blocks."""
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    good = ExplanationStatement(
        kind="evaluative",
        text="The recorded figure is 0.50.",
        finding_id=finding.finding_id,
        label="risk_finding",
    )
    bad = ExplanationStatement(
        kind="evaluative",
        text="The recorded figure is 50.0%.",
        finding_id=finding.finding_id,
        label="risk_finding",
    )
    (good_check,) = verify_statements([good], [finding.evidence], [finding])
    (bad_check,) = verify_statements([bad], [finding.evidence], [finding])
    assert good_check.supported is True
    assert bad_check.supported is False


def test_plain_date_period_label_is_a_reference_not_a_figure() -> None:
    evidence = [make_evidence(result="0.120000")]
    statement = ExplanationStatement(
        kind="number",
        text="Net margin for the period ended 30 September 2025: 12.0%.",
        value="0.120000",
        evidence_index=0,
    )
    (check,) = verify_statements([statement], evidence, None, [MARGIN])
    assert check.supported is True


def test_displayed_number_spans_keep_affixes() -> None:
    text = (
        "Revenue grew +17.8% to ≈ $19.3 billion, a current ratio of 1.22× "
        "and a score of 8 of 9 for the period ended 30 September 2025."
    )
    assert displayed_number_spans(text) == ["+17.8%", "≈ $19.3 billion", "1.22×", "8 of 9"]
    assert displayed_number_spans("اسکور 9 میں سے 8 ہے، نقد بہاؤ ≈ $19.3 ارب۔") == [
        "9 میں سے 8",
        "≈ $19.3 ارب",
    ]
    assert displayed_number_spans("Cash flow was ≈ PKR 1.2 million and €19.3 billion.") == [
        "≈ PKR 1.2 million",
        "€19.3 billion",
    ]
