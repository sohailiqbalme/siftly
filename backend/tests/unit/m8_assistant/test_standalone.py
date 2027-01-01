"""Unit tests for the standalone (no-company) assistant (FR-12, FR-17).

Definitions must come from the published catalogue (config names,
registry formula text, glossary wording mirrored from packages/i18n);
no company figure is ever stated and advice is declined in English,
Urdu, and Roman Urdu.
"""

import json
from pathlib import Path

import pytest

from app.modules.m3_analysis.api import list_metric_catalogue
from app.modules.m8_assistant.domain import templates
from app.modules.m8_assistant.domain.standalone import (
    answer_standalone_question,
    detect_script,
)

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[4]


def test_definition_comes_from_catalogue() -> None:
    """'What is net margin?' answers with glossary meaning + registry formula."""
    answer = answer_standalone_question("What is net margin?", "en")
    assert answer.mode == "deterministic_fallback"
    assert "Net margin" in answer.answer_text
    assert "Net income / Revenue" in answer.answer_text
    assert "left as profit after all costs" in answer.answer_text
    assert "No company is selected" in answer.answer_text
    # No company figure; the definition cites its methodology record.
    assert len(answer.cited_evidence) == 1
    assert answer.cited_evidence[0].inputs["concept_id"] == "MET-005"
    assert answer.claims and all(claim.supported for claim in answer.claims)


def test_every_catalogue_formula_is_the_registry_formula() -> None:
    """Each definition states exactly the M3 registry formula text."""
    for entry in list_metric_catalogue():
        answer = answer_standalone_question(f"What is {entry.name}?", "en")
        assert entry.formula in answer.answer_text, entry.metric_id


def test_glossary_wording_matches_i18n_catalogue() -> None:
    """Templates glossary text still matches packages/i18n exactly (no drift)."""
    en = json.loads((REPO_ROOT / "packages/i18n/src/en.json").read_text(encoding="utf-8"))
    ur = json.loads((REPO_ROOT / "packages/i18n/src/ur.json").read_text(encoding="utf-8"))
    for index, (en_formula, ur_formula) in enumerate(
        zip(en["docs"]["formulas"], ur["docs"]["formulas"], strict=True), start=1
    ):
        metric_id = f"MET-{index:03d}"
        assert templates.metric_measures("en", metric_id) == en_formula["measures"]
        assert templates.metric_measures("ur", metric_id) == ur_formula["measures"]
    for index, (en_rule, ur_rule) in enumerate(
        zip(en["docs"]["riskRules"], ur["docs"]["riskRules"], strict=True), start=1
    ):
        rule_id = f"RULE-{index:03d}"
        assert templates.rule_checks("en", rule_id) == en_rule["checks"]
        assert templates.rule_checks("ur", rule_id) == ur_rule["checks"]
        assert templates.rule_label("en", rule_id) == en_rule["name"]
        assert templates.rule_label("ur", rule_id) == ur_rule["name"]


def test_value_question_is_honest_not_available_with_definition() -> None:
    """'What is the net margin?' asks for a value: not available, then meaning."""
    answer = answer_standalone_question("What is the net margin?", "en")
    assert answer.answer_text.startswith("Not available without a selected company")
    assert "Net income / Revenue" in answer.answer_text


def test_company_specific_intents_need_a_company() -> None:
    """Summary, findings, and reported-line values need a selected company."""
    for question in (
        "Show me the summary",
        "What are the risk findings?",
        "What was the revenue?",
        "Compare the debt with peers",
    ):
        answer = answer_standalone_question(question, "en")
        assert "company" in answer.answer_text.lower(), question
        assert answer.cited_evidence == [], question


def test_line_item_definition_is_educational() -> None:
    """'What is revenue?' explains the reported line, with no value."""
    answer = answer_standalone_question("What is revenue?", "en")
    assert "reported line" in answer.answer_text
    assert "not calculated from other lines" in answer.answer_text


def test_methodology_topics() -> None:
    """Peer, evidence, missing-data, and risk methodology in plain words."""
    peer = answer_standalone_question("How does peer comparison work?", "en")
    assert "median" in peer.answer_text and "range" in peer.answer_text
    assert "no ranking" in peer.answer_text.lower()
    evidence = answer_standalone_question("Where does the data come from?", "en")
    assert "evidence" in evidence.answer_text
    missing = answer_standalone_question("Why does it say not available?", "en")
    assert "fails closed" in missing.answer_text
    risk = answer_standalone_question("What do the risk checks look at?", "en")
    assert "Liquidity risk" in risk.answer_text
    assert "Data quality" in risk.answer_text
    assert "project-defined" in risk.answer_text


def test_rule_definition_names_no_threshold_value() -> None:
    """A rule meaning comes from the glossary; config limits stay unquoted."""
    answer = answer_standalone_question("What is liquidity risk?", "en")
    assert "pay its short-term bills" in answer.answer_text
    assert "project-defined" in answer.answer_text
    assert "1.2" not in answer.answer_text
    assert "0.8" not in answer.answer_text


def test_advice_is_declined_in_en_ur_and_roman() -> None:
    """No advice standalone either, in any of the three scripts."""
    en = answer_standalone_question("Should I buy this stock?", "en")
    assert en.mode == "scope_declined"
    ur = answer_standalone_question("کیا مجھے یہ حصص خریدنا چاہیے؟", "ur")
    assert ur.mode == "scope_declined"
    roman = answer_standalone_question("kya mujhe yeh share khareedna chahiye", "ur", roman=True)
    assert roman.mode == "scope_declined"
    assert "mashwara nahi deta" in roman.answer_text


def test_urdu_definition_by_urdu_label() -> None:
    """A figure asked by its Urdu label answers in Urdu with the formula."""
    answer = answer_standalone_question("خالص منافع کا تناسب کیا ہے؟", "ur")
    assert answer.language == "ur"
    assert "خالص منافع کا تناسب" in answer.answer_text
    assert "Net income / Revenue" in answer.answer_text


def test_roman_urdu_definition_and_topics() -> None:
    """Roman Urdu questions get Roman Urdu answers, formula unchanged."""
    definition = answer_standalone_question("net margin kya hai", "ur", roman=True)
    assert "kitna bachta hai" in definition.answer_text
    assert "Net income / Revenue" in definition.answer_text
    peer = answer_standalone_question("peer comparison kaise kaam karta hai", "ur", roman=True)
    assert "median" in peer.answer_text and "ranking nahi" in peer.answer_text
    greeting = answer_standalone_question("assalam o alaikum", "ur", roman=True)
    assert "Assalam o alaikum" in greeting.answer_text
    personal = answer_standalone_question("mera naam kya hai", "ur", roman=True)
    assert personal.mode == "scope_declined"


def test_detect_script() -> None:
    """Script detection: Urdu script, Roman Urdu, and plain English."""
    assert detect_script("خالص منافع کا تناسب کیا ہے؟") == "ur"
    assert detect_script("net margin kya hai") == "roman"
    assert detect_script("assalam o alaikum") == "roman"
    assert detect_script("tum kaun ho") == "roman"
    assert detect_script("What is net margin?") is None
    assert detect_script("How do I select a company?") is None


def test_unmatched_is_honest() -> None:
    """An unmatched question is not guessed and not a summary dump."""
    answer = answer_standalone_question("blabla xyzzy", "en")
    assert "won't guess" in answer.answer_text
    assert answer.mode == "deterministic_fallback"


def test_altman_value_question_states_financials_applicability() -> None:
    """QA-S3-07: Altman value/evidence questions state the exclusion.

    No sector is guessed for the named company and no score is stated:
    the answer says Financials are not applicable and that stored sector
    proof / verified inputs are insufficient here (EN, UR, Roman Urdu).
    """
    for question in (
        "What is the Altman Z-Score for JPM?",
        "Show Altman Z-Score evidence for BAC.",
        "Show Altman Z-Score evidence for V.",
        "How did Altman Z-Score change for MS versus prior period?",
    ):
        answer = answer_standalone_question(question, "en")
        assert "does not apply" in answer.answer_text
        assert "Financials" in answer.answer_text
        assert "not applicable" in answer.answer_text
        assert "insufficient" in answer.answer_text
        assert "not available" in answer.answer_text
        assert answer.cited_evidence == []
    ur = answer_standalone_question("JPM کے Altman Z-Score کا ثبوت دکھائیں۔", "ur")
    assert "لاگو نہیں" in ur.answer_text
    assert "مالیاتی" in ur.answer_text
    assert "ناکافی" in ur.answer_text
    roman = answer_standalone_question("JPM ka Altman Z-Score evidence dikhao", "ur", roman=True)
    assert "not applicable" in roman.answer_text
    assert "insufficient" in roman.answer_text


def test_altman_definition_still_explains_with_exclusion() -> None:
    """A definition question keeps the catalogue definition + exclusion."""
    answer = answer_standalone_question("What does Altman Z-Score mean?", "en")
    assert "Altman Z-Score" in answer.answer_text
    assert "does not apply to banks" in answer.answer_text


def test_ambiguous_ticker_clarification_states_abstention() -> None:
    """Ambiguous "MS" value questions clarify AND state the abstention.

    No figure, peer median/range, or missing-input estimate is shown
    until the company is named in full or selected (EN + UR).
    """
    for question in (
        "How did Gross margin for MS change versus the prior consecutive period, with evidence?",
        "How does MS compare on Current ratio with the peer median and range?",
        "The latest filing for MS is missing an input needed for Quick ratio. "
        "What should the system show?",
    ):
        answer = answer_standalone_question(question, "en")
        assert "could mean more than one thing" in answer.answer_text
        assert "insufficient" in answer.answer_text
        assert "not available" in answer.answer_text
        assert "peer median" in answer.answer_text
        assert answer.cited_evidence == []
    ur = answer_standalone_question("MS کے Altman Z-Score کا ثبوت دکھائیں۔", "ur")
    # Altman applicability wins over clarification, in Urdu.
    assert "لاگو نہیں" in ur.answer_text


def test_ev_ebitda_definition_names_the_abbreviation() -> None:
    """EV/EBITDA explanations name the abbreviation the user asked about."""
    for question in (
        "What does EV/EBITDA mean for RTX, in simple words?",
        "How is EV/EBITDA calculated for AAPL? Give the formula and its inputs.",
    ):
        answer = answer_standalone_question(question, "en")
        assert "EV/EBITDA" in answer.answer_text
        assert "Formula:" in answer.answer_text
