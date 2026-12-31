"""Displayed-text guard tests: tampered text is blocked (FR-11, FR-13).

A schema-valid draft whose structured fields are honest but whose
displayed words carry a different figure, an extra unverified figure,
advice, a prediction, or an unchecked causal/evaluative claim must be
blocked for every statement kind, downgrading the answer to the
deterministic fallback.
"""

import pytest

from app.contracts.assistant import ExplanationStatement
from app.contracts.evidence import Evidence
from app.modules.m7_explain_verify import api as m7_api
from app.modules.m7_explain_verify.domain.text_guard import numeric_tokens
from app.modules.m7_explain_verify.domain.verifier import verify_statements
from tests.unit.m6_evidence.example_inputs import make_evidence, make_finding

pytestmark = pytest.mark.unit

EVIDENCE = [make_evidence(result="0.120000")]
FINDING = make_finding("RULE-001", triggered=True, result="0.500000")


def _supported(statement: ExplanationStatement) -> bool:
    (check,) = verify_statements([statement], EVIDENCE, [FINDING])
    return check.supported


# --- Number statements: text must carry exactly the verified value ---


def test_number_text_tampered_figure_blocked_despite_honest_value() -> None:
    """Text says 0.99, value field says 0.120000: blocked, never shown."""
    statement = ExplanationStatement(
        kind="number",
        text="Net margin is 0.99.",
        value="0.120000",
        evidence_index=0,
    )
    assert _supported(statement) is False
    explanation = m7_api.verify_statements([statement], EVIDENCE)
    assert explanation.mode == "deterministic_fallback"
    assert "0.99" not in explanation.answer_text


def test_number_text_extra_unverified_figure_blocked() -> None:
    """The exact value plus one extra figure in the text: blocked."""
    statement = ExplanationStatement(
        kind="number",
        text="Net margin is 0.120000, up from 0.080000 last year.",
        value="0.120000",
        evidence_index=0,
    )
    assert _supported(statement) is False


def test_number_text_without_the_value_blocked() -> None:
    """A number statement whose text omits the figure: blocked."""
    statement = ExplanationStatement(
        kind="number",
        text="Net margin improved this year.",
        value="0.120000",
        evidence_index=0,
    )
    assert _supported(statement) is False


def test_number_text_percent_conversion_blocked() -> None:
    """12% is a conversion of 0.12, not the exact verified value: blocked."""
    statement = ExplanationStatement(
        kind="number",
        text="Net margin is 12%.",
        value="0.120000",
        evidence_index=0,
    )
    assert _supported(statement) is False


def test_number_text_exact_value_with_date_passes_but_internal_code_blocks() -> None:
    """ISO dates are references, not quantity claims; an internal metric
    code in displayed text is blocked (plain name only for users)."""
    statement = ExplanationStatement(
        kind="number",
        text="Net margin for 2024-09-30: 0.120000.",
        value="0.120000",
        evidence_index=0,
    )
    assert _supported(statement) is True
    coded = statement.model_copy(update={"text": "Net margin (MET-005) for 2024-09-30: 0.120000."})
    assert _supported(coded) is False


def test_number_text_urdu_digits_of_exact_value_passes() -> None:
    """The exact value written in Urdu digits is the same figure."""
    statement = ExplanationStatement(
        kind="number",
        text="خالص منافع ۰٫۱۲۰۰۰۰ ہے۔",
        value="0.120000",
        evidence_index=0,
    )
    assert _supported(statement) is True


def test_number_text_advice_blocked() -> None:
    statement = ExplanationStatement(
        kind="number",
        text="Net margin is 0.120000, so you should buy.",
        value="0.120000",
        evidence_index=0,
    )
    assert _supported(statement) is False


# --- Plain statements: no longer auto-passed unchecked ---


@pytest.mark.parametrize(
    "text",
    [
        "Revenue grew to 999999999 this year.",
        "You should buy this stock now.",
        "We recommend buying.",
        "The price target is higher from here.",
        "The share price will rise soon.",
        "Margins fell because costs rose.",
        "آپ کو چاہیے کہ خریدنا چاہیے۔",
        "قیمت بڑھے گی۔",
        "aap ko chahiye, kharidna chahiye.",
    ],
)
def test_plain_statement_unchecked_text_blocked(text: str) -> None:
    assert _supported(ExplanationStatement(kind="plain", text=text)) is False


def test_plain_statement_clean_text_passes() -> None:
    statement = ExplanationStatement(kind="plain", text="Here is what the verified figures show.")
    assert _supported(statement) is True


def test_plain_statement_evidence_linked_formula_number_passes() -> None:
    """Quoting a formula coefficient from the evidence is linked, not invented."""
    evidence = [
        make_evidence(
            result="2.500000",
            formula="Altman Z-Score: Z = 1.2*X1 + 1.4*X2 (Altman, 1968)",
        )
    ]
    statement = ExplanationStatement(
        kind="plain", text="Formula: Altman Z-Score: Z = 1.2*X1 + 1.4*X2 (Altman, 1968)."
    )
    (check,) = verify_statements([statement], evidence)
    assert check.supported is True
    assert check.supporting_evidence_index == 0


def _peer_comparison_evidence() -> list[Evidence]:
    """Comparison evidence naming one peer in its input keys (M5 shape)."""
    return [
        make_evidence(
            result="not_comparable",
            formula="median and range of peer values (FR-8)",
            inputs={
                "peer.sec:0001652044.value": "insufficient_data",
                "peer.sec:0001652044.period_end": "2024-12-31",
            },
        )
    ]


def test_plain_statement_peer_identifier_from_evidence_input_key_passes() -> None:
    """Q40 regression: a not-comparable reason naming a peer by its
    company id quotes an identifier the cited evidence itself records
    (as an input name), so it is linked, not an unverified number."""
    statement = ExplanationStatement(
        kind="plain",
        text=(
            "Gross margin: not comparable — it does not apply to, "
            "or lacks data for, peer(s): sec:0001652044 (insufficient_data)."
        ),
    )
    (check,) = verify_statements([statement], _peer_comparison_evidence())
    assert check.supported is True
    assert check.supporting_evidence_index == 0
    coded = statement.model_copy(update={"text": "Gross margin (MET-003): not comparable."})
    (coded_check,) = verify_statements([coded], _peer_comparison_evidence())
    assert coded_check.supported is False


@pytest.mark.parametrize(
    "text",
    [
        # Same identifier shape, but no such peer in the evidence.
        "Gross margin: not comparable — lacks data for peer(s): sec:9999999999.",
        # The real peer identifier plus one extra unverified figure.
        "Peer sec:0001652044 reported revenue of 999999999.",
    ],
)
def test_plain_statement_tampered_identifier_or_figure_still_blocked(text: str) -> None:
    """Input-key linking does not open a hole: identifiers and figures
    absent from the evidence still block the statement."""
    statement = ExplanationStatement(kind="plain", text=text)
    (check,) = verify_statements([statement], _peer_comparison_evidence())
    assert check.supported is False


# --- Evaluative statements: label match is not enough ---


@pytest.mark.parametrize(
    "text",
    [
        "This is a risk finding and debt is 777777.",
        "This is a risk finding, so you should sell.",
        "This is a risk finding because leverage rose.",
        "یہ خطرہ ہے، بیچنا چاہیے۔",
    ],
)
def test_evaluative_statement_tampered_text_blocked(text: str) -> None:
    statement = ExplanationStatement(
        kind="evaluative",
        text=text,
        finding_id=FINDING.finding_id,
        label="risk_finding",
    )
    assert _supported(statement) is False


def test_evaluative_statement_clean_text_passes_and_cites() -> None:
    statement = ExplanationStatement(
        kind="evaluative",
        text="This finding needs attention.",
        finding_id=FINDING.finding_id,
        label="risk_finding",
    )
    (check,) = verify_statements([statement], [FINDING.evidence], [FINDING])
    assert check.supported is True
    assert check.supporting_evidence_index == 0


# --- Causal statements: hypothesis flag is not enough ---


@pytest.mark.parametrize(
    "text",
    [
        "Margins fell because costs rose to 424242.",
        "Margins fell because costs rose, so you should sell.",
    ],
)
def test_causal_hypothesis_tampered_text_blocked(text: str) -> None:
    statement = ExplanationStatement(kind="causal", text=text, hypothesis=True)
    assert _supported(statement) is False


def test_causal_hypothesis_clean_text_passes() -> None:
    statement = ExplanationStatement(
        kind="causal", text="Margins may have fallen as costs rose.", hypothesis=True
    )
    assert _supported(statement) is True


# --- Tokenizer shape ---


def test_numeric_tokens_masks_references() -> None:
    text = "MET-005 for 2024-09-30, version 1.0.0, filing 0000320193-24-000123: 0.12"
    assert numeric_tokens(text) == ["0.12"]


def test_numeric_tokens_normalizes_grouping_and_urdu_digits() -> None:
    assert numeric_tokens("Revenue 1,234,567 and ۱۲٫۵ percent") == [
        "1234567",
        "12.5",
    ]


def test_raw_close_never_enters_linked_tokens() -> None:
    """D99: a share_price evidence input links no number for the verifier.

    Even a legacy record built with the numeric close is redacted at
    the Evidence contract, so a statement quoting the close is an
    unverified number and blocks.
    """
    evidence = [
        make_evidence(
            result="10",
            inputs={"share_price": "987.65", "share_price_provider": "twelve_data"},
        )
    ]
    assert evidence[0].inputs["share_price"] == "withheld"
    statement = ExplanationStatement(
        kind="plain",
        text="The share price was 987.65 at period end.",
    )
    (check,) = verify_statements([statement], evidence, [])
    assert check.supported is False
