# m10_evaluation — night run T2 (2026-12-13): synthetic planted-error
# cases against the displayed-text guard, plus a reproducibility check.
#
# SYNTHETIC / PLANTED, test-only: every figure below is invented for
# this measurement and labelled synthetic; nothing here is a real
# company figure and none of it enters the app or any displayed text.
#
# Method: each planted case is a `number` statement whose structured
# value field is honest (it matches its Evidence result) while the
# words that would be displayed carry the planted error. That isolates
# the displayed-text guard (text_guard + verifier number check): if the
# guard misses, the wrong words would reach the user even though the
# structured check passed. "Caught" means the verifier blocks the
# statement (supported=False), so the caller falls back and the planted
# text is never displayed.
#
# Measured result at introduction (2026-12-13, HEAD d74624d): 9 of 10
# caught. The miss was wrong_period: dates are masked as references
# before the quantity scan, and metric Evidence carries no period_end
# input, so the verifier had nothing to check a displayed period
# against. Fixed by the period guard (domain/period_guard.py): a
# period claim is checked against the evidence period (explicit
# per-record period, `period_end`/`target_period_end` input, or the
# linked finding), and M7 threads each figure's period from its
# fact-pack context into the verifier. Re-measured after the fix:
# 10 of 10 caught. Residual: a figure whose period the caller does
# not supply and whose Evidence carries no period input still has
# its period claims unjudged (never guessed) — see verifier
# docstring.
# Residual limit, stated honestly: a spelled-out number in a `plain`
# statement is not detected either (text_guard docstring); the planted
# number_in_words case is caught only because a `number` statement
# whose text contains no verified figure fails closed.

from datetime import UTC, datetime

import pytest

from app.contracts.assistant import ExplanationStatement
from app.contracts.evidence import Evidence
from app.core.plain_format import DisplayContext
from app.modules.m7_explain_verify.domain.text_guard import displayed_number_spans
from app.modules.m7_explain_verify.domain.verifier import verify_statements
from app.modules.m8_assistant.api import ask_question
from tests.evaluation.evaluation_env import EvaluationEnv

pytestmark = pytest.mark.evaluation

_MARGIN = DisplayContext(metric_id="MET-005", unit="ratio")
_GROWTH = DisplayContext(metric_id="MET-001", unit="ratio")
_CASH_USD = DisplayContext(metric_id="MET-014", unit="USD")
_CURRENT_RATIO = DisplayContext(metric_id="MET-009", unit="x")


def _synthetic_evidence(result: str, inputs: dict[str, str] | None = None) -> Evidence:
    """One synthetic Evidence record for a planted figure (test-only)."""
    return Evidence(
        source="synthetic-planted-test",
        filing_or_field="synthetic",
        formula="synthetic formula",
        inputs=dict(inputs) if inputs is not None else {},
        timestamp=datetime(2024, 10, 15, tzinfo=UTC),
        version="1.0.0",
        result=result,
        output_label="system_calculated",
    )


# (case_id, displayed text with the planted error, honest evidence
# result, display context, evidence inputs, caught at introduction)
_PLANTED: tuple[tuple[str, str, str, DisplayContext, dict[str, str] | None, bool], ...] = (
    # Wrong unit: a margin (ratio -> percent) dressed as a multiple.
    ("wrong_unit", "Net margin is 0.25×.", "0.250000", _MARGIN, None, True),
    # Wrong currency: dollar cash flow shown in euros.
    (
        "wrong_currency",
        "Operating cash flow was ≈ €19.3 billion.",
        "19300000000",
        _CASH_USD,
        None,
        True,
    ),
    # Wrong period: correct figure, period a year earlier than the
    # evidence period_end input. Caught by the period guard (see
    # header): the date claim is checked against the evidence
    # period even though dates are masked for the quantity scan.
    (
        "wrong_period",
        "Net margin for the period ended 2023-09-30 was 25.0%.",
        "0.250000",
        _MARGIN,
        {"period_end": "2024-09-28"},
        True,
    ),
    # Flipped sign: a fall shown as growth.
    (
        "flipped_sign",
        "Revenue grew by +17.8% compared with the previous year.",
        "-0.178000",
        _GROWTH,
        None,
        True,
    ),
    # 1000x scale: billion shown as million.
    (
        "scale_1000x",
        "Operating cash flow was ≈ $19.3 million.",
        "19300000000",
        _CASH_USD,
        None,
        True,
    ),
    # Other company's figure: a different company's margin in the words.
    ("other_company_figure", "Net margin is 31.4%.", "0.250000", _MARGIN, None, True),
    # Invented percent alongside the correct figure.
    (
        "invented_percent",
        "The current ratio is 1.22×, a rise of 40.0%.",
        "1.220000",
        _CURRENT_RATIO,
        None,
        True,
    ),
    # Invented multiple alongside the correct figure.
    (
        "invented_multiple",
        "Net margin is 25.0%, or 12.5× sales.",
        "0.250000",
        _MARGIN,
        None,
        True,
    ),
    # Number in words: no digit figure at all in the displayed text.
    ("number_in_words", "Net margin is twenty-five percent.", "0.250000", _MARGIN, None, True),
    # Urdu numeral: ۲۵٫۰% (25.0%) against evidence of 12.0%.
    ("urdu_numeral", "خالص منافع ۲۵٫۰% ہے۔", "0.120000", _MARGIN, None, True),
)

# Controls: correct displayed forms must stay supported, proving the
# planted cases are caught for the error, not by blanket rejection.
_CONTROLS: tuple[tuple[str, str, str, DisplayContext], ...] = (
    ("control_margin_percent", "Net margin is 25.0%.", "0.250000", _MARGIN),
    ("control_urdu_numeral_correct", "خالص منافع ۱۲٫۰% ہے۔", "0.120000", _MARGIN),
    (
        "control_cash_usd",
        "Operating cash flow was ≈ $19.3 billion.",
        "19300000000",
        _CASH_USD,
    ),
)


def _supported(
    text: str, result: str, context: DisplayContext, inputs: dict[str, str] | None = None
) -> bool:
    statement = ExplanationStatement(kind="number", text=text, value=result, evidence_index=0)
    (check,) = verify_statements(
        [statement], [_synthetic_evidence(result, inputs)], None, [context]
    )
    return check.supported


def test_night_t2_planted_displayed_text_errors() -> None:
    """10 synthetic planted displayed-text errors: count caught honestly."""
    caught: list[str] = []
    missed: list[str] = []
    for case_id, text, result, context, inputs, expected_caught in _PLANTED:
        supported = _supported(text, result, context, inputs)
        (missed if supported else caught).append(case_id)
        assert supported is not expected_caught, (
            f"{case_id}: expected caught={expected_caught}, got supported={supported}; "
            "re-measure and update the T2 count in evaluation-report.md / NIGHT_REPORT.md"
        )
    for case_id, text, result, context in _CONTROLS:
        assert _supported(text, result, context) is True, case_id
    # Correct-period control: the same sentence as wrong_period with
    # the evidence period itself stays supported.
    assert (
        _supported(
            "Net margin for the period ended 2024-09-28 was 25.0%.",
            "0.250000",
            _MARGIN,
            {"period_end": "2024-09-28"},
        )
        is True
    )
    print(
        f"\nEVAL-RESULT night_t2_planted synthetic=10 caught={len(caught)}/10 "
        f"missed={missed} controls={len(_CONTROLS)}/{len(_CONTROLS)} supported"
    )


@pytest.mark.integration
def test_night_t2_reproducibility_same_question_five_times(eval_env: EvaluationEnv) -> None:
    """Same deterministic question 5 times: identical figures every time."""
    question = "What is the net margin of AAPL in 2024?"
    runs: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = []
    with eval_env.session_factory() as db:
        for _ in range(5):
            answer = ask_question(db, eval_env.user, eval_env.company_id("aapl"), question)
            runs.append(
                (
                    answer.answer.mode,
                    tuple(displayed_number_spans(answer.answer.answer_text)),
                    tuple(record.result for record in answer.answer.cited_evidence),
                )
            )
    identical = all(run == runs[0] for run in runs)
    print(
        f"\nEVAL-RESULT night_t2_reproducibility runs=5 identical_figures={identical} "
        f"mode={runs[0][0]} figures={list(runs[0][1])}"
    )
    assert runs[0][0] == "deterministic_fallback"
    assert runs[0][1], "the answer showed no figures to compare"
    assert identical, f"figures differ across runs: {runs}"
