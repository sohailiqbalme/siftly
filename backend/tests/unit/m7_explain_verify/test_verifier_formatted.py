"""Verifier tests for plain formatted figures (percent/compact/ratio/score).

A displayed figure traces to evidence only as the exact value or
exactly a canonical plain form of it (app.core.plain_format). Correct
formatted forms pass; a wrong percent, a wrong compact amount, a
non-canonical conversion, and an invented number are all blocked —
formatting is allowed, changing the figure is not.
"""

import pytest

from app.contracts.assistant import ExplanationStatement
from app.modules.m7_explain_verify.domain.text_guard import displayed_number_spans
from app.modules.m7_explain_verify.domain.verifier import verify_statements
from tests.unit.m6_evidence.example_inputs import make_evidence, make_finding

pytestmark = pytest.mark.unit


def _number_supported(text: str, result: str) -> bool:
    evidence = [make_evidence(result=result)]
    statement = ExplanationStatement(kind="number", text=text, value=result, evidence_index=0)
    (check,) = verify_statements([statement], evidence)
    return check.supported


@pytest.mark.parametrize(
    ("text", "result"),
    [
        ("Net margin is 12.0%.", "0.120000"),
        ("Revenue grew by +17.8% compared with the previous year.", "0.178000"),
        ("Revenue fell by -5.0% compared with the previous year.", "-0.050000"),
        ("Operating cash flow was $19.3 billion.", "19300000000"),
        ("Free cash flow was -$1.2 million.", "-1200000"),
        ("The current ratio is 1.22×.", "1.220000"),
        ("The Piotroski F-Score is 8 of 9.", "8"),
        ("The Altman Z-Score is 2.85.", "2.851200"),
        ("Net margin is 0.120000.", "0.120000"),  # exact value still passes
        ("خالص منافع 12.0% ہے۔", "0.120000"),
        ("اسکور 9 میں سے 8 ہے۔", "8"),
    ],
)
def test_number_text_canonical_formatted_figure_passes(text: str, result: str) -> None:
    assert _number_supported(text, result) is True


@pytest.mark.parametrize(
    ("text", "result"),
    [
        ("Net margin is 12.1%.", "0.120000"),  # wrong percent
        ("Net margin is 12%.", "0.120000"),  # non-canonical conversion
        ("Revenue grew by +17.9%.", "0.178000"),  # wrong signed percent
        ("Revenue grew by 17.8%.", "-0.178000"),  # sign flipped
        ("Operating cash flow was $19.4 billion.", "19300000000"),  # wrong compact
        ("Operating cash flow was $19.3 million.", "19300000000"),  # wrong scale
        ("Operating cash flow was 19.3.", "19300000000"),  # scale word dropped
        ("The current ratio is 1.23×.", "1.220000"),  # wrong ratio
        ("The Piotroski F-Score is 9 of 9.", "8"),  # wrong score
        ("The Altman Z-Score is 2.86.", "2.851200"),  # wrong rounding
        ("Net margin is 12.0%, up from 9.0% last year.", "0.120000"),  # extra figure
        ("Net margin is 12.0% and revenue was 999999999.", "0.120000"),  # invented
    ],
)
def test_number_text_tampered_formatted_figure_blocked(text: str, result: str) -> None:
    assert _number_supported(text, result) is False


def test_plain_statement_formatted_figure_linked_to_evidence_passes() -> None:
    evidence = [make_evidence(result="0.120000")]
    statement = ExplanationStatement(kind="plain", text="The net margin was 12.0%.")
    (check,) = verify_statements([statement], evidence)
    assert check.supported is True
    assert check.supporting_evidence_index == 0


@pytest.mark.parametrize(
    "text",
    [
        "The net margin was 12.1%.",  # wrong percent in plain text
        "The net margin was 12%.",  # non-canonical percent in plain text
        "Cash flow was $19.4 billion.",  # invented compact amount
        "The score was 8 of 9.",  # score with no such evidence result
    ],
)
def test_plain_statement_unlinked_formatted_figure_blocked(text: str) -> None:
    evidence = [make_evidence(result="0.120000")]
    statement = ExplanationStatement(kind="plain", text=text)
    (check,) = verify_statements([statement], evidence)
    assert check.supported is False


def test_evaluative_statement_formatted_figure_must_trace() -> None:
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    good = ExplanationStatement(
        kind="evaluative",
        text="The recorded figure is 50.0%.",
        finding_id=finding.finding_id,
        label="risk_finding",
    )
    bad = ExplanationStatement(
        kind="evaluative",
        text="The recorded figure is 51.0%.",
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
    (check,) = verify_statements([statement], evidence)
    assert check.supported is True


def test_displayed_number_spans_keep_affixes() -> None:
    text = (
        "Revenue grew +17.8% to $19.3 billion, a current ratio of 1.22× "
        "and a score of 8 of 9 for the period ended 30 September 2025."
    )
    assert displayed_number_spans(text) == ["+17.8%", "$19.3 billion", "1.22×", "8 of 9"]
    assert displayed_number_spans("اسکور 9 میں سے 8 ہے، نقد بہاؤ $19.3 ارب۔") == [
        "9 میں سے 8",
        "$19.3 ارب",
    ]
