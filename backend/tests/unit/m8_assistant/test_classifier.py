"""Unit tests for the M8 question classifier (FR-12, M8-01)."""

import pytest

from app.modules.m8_assistant.domain.classifier import classify_question

pytestmark = pytest.mark.unit


def test_metric_question_names_the_metric() -> None:
    """A question naming a metric classifies as metric with its id (M8-01)."""
    result = classify_question("What is the net margin?")
    assert result.intent == "metric"
    assert result.metric_ids == ("MET-005",)


def test_metric_question_matches_by_id_and_alias() -> None:
    """Metric ids and short forms (roe, p/e, fcf) classify the metric (M8-01)."""
    assert classify_question("Show MET-006.").metric_ids == ("MET-006",)
    assert classify_question("What is the ROE?").metric_ids == ("MET-006",)
    assert classify_question("What is the P/E?").metric_ids == ("MET-020",)
    assert classify_question("What is the FCF?").metric_ids == ("MET-015",)
    assert classify_question("What is the Altman Z-Score?").metric_ids == ("MET-025",)


def test_longer_phrase_wins_over_shorter() -> None:
    """'Free cash flow margin' matches MET-016, not MET-015 (M8-01)."""
    result = classify_question("What is the free cash flow margin?")
    assert result.metric_ids == ("MET-016",)
    assert classify_question("What is the free cash flow?").metric_ids == ("MET-015",)


def test_bare_margin_word_matches_every_margin_metric() -> None:
    """A bare 'margin' matches all four margin metrics (M8-01)."""
    result = classify_question("What is the margin?")
    assert result.intent == "metric"
    assert result.metric_ids == ("MET-003", "MET-004", "MET-005", "MET-016")


def test_period_year_is_extracted() -> None:
    """A 4-digit year in the question selects that period (M8-01)."""
    result = classify_question("What was the net margin in 2023?")
    assert result.intent == "metric"
    assert result.metric_ids == ("MET-005",)
    assert result.period_year == 2023
    assert classify_question("What is the net margin?").period_year is None


def test_period_year_needs_a_period_context() -> None:
    """A year in a citation or model name is not a period (M08)."""
    assert classify_question("What is the Altman Z-Score (Altman, 1968)?").period_year is None
    assert classify_question("Explain the Piotroski 2000 F-score.").period_year is None
    assert classify_question("What is the net margin for 2024?").period_year == 2024
    assert classify_question("Show the 2023 results for net margin.").period_year == 2023
    assert classify_question("What was the net margin in FY2024?").period_year == 2024
    assert classify_question("What was the net margin for fiscal 2023?").period_year == 2023


def test_finding_question_names_the_rule() -> None:
    """A question naming a rule classifies as finding with its id (M8-01)."""
    result = classify_question("Explain RULE-001.")
    assert result.intent == "finding"
    assert result.rule_ids == ("RULE-001",)
    assert classify_question("What are the findings?").intent == "finding"
    assert classify_question("What are the risks?").intent == "finding"


def test_comparison_word_wins_and_carries_the_metric() -> None:
    """A comparison question compares the metric it names (M8-01)."""
    result = classify_question("Compare the net margin with peers.")
    assert result.intent == "comparison"
    assert result.metric_ids == ("MET-005",)
    assert classify_question("How does this company compare with its peers?").intent == (
        "comparison"
    )


def test_definition_question_with_a_metric() -> None:
    """'What is X' for a named metric classifies as definition (M8-01)."""
    result = classify_question("What is net margin?")
    assert result.intent == "definition"
    assert result.metric_ids == ("MET-005",)
    assert classify_question("What does RULE-002 mean?").intent == "definition"


def test_definition_without_a_metric_is_unmatched() -> None:
    """'What is' with nothing the system knows is unmatched, never a guess (M8-01)."""
    assert classify_question("What is the weather?").intent == "unmatched"


def test_summary_question() -> None:
    """An overview question classifies as summary (M8-01)."""
    assert classify_question("Summarise the analysis.").intent == "summary"
    assert classify_question("Give me an overview.").intent == "summary"


def test_unmatched_question() -> None:
    """A question matching nothing classifies as unmatched (M8-01)."""
    result = classify_question("Tell me a joke.")
    assert result.intent == "unmatched"
    assert result.metric_ids == ()
    assert result.rule_ids == ()


def test_urdu_intent_words_classify() -> None:
    """Urdu intent words classify the question the same way (M8-01, FR-17)."""
    assert classify_question("موازنہ کریں۔").intent == "comparison"
    assert classify_question("خطرہ بتائیں۔").intent == "finding"
    assert classify_question("خلاصہ بتائیں۔").intent == "summary"
    assert classify_question("تازہ ترین فائلنگ میں کیا تھا؟").intent == "summary"


def test_latest_filing_starter_classifies_as_summary() -> None:
    """The UI starter question about the latest filing routes to summary."""
    assert classify_question("What did the latest filing show?").intent == "summary"


def test_derived_cues_resolve_or_clarify_never_ingredient() -> None:
    """Fresh derived paraphrases resolve exactly; unresolved clarify."""
    resolved = {
        "Har sau rupay ki bikri mein aakhir mein kitna munafa reh gaya?": "MET-005",
        "Munafa kul wasail par kitna banta hai?": "MET-007",
        "Asal kaam kaj ne cash paida ki ya khatam ki?": "MET-014",
    }
    for question, metric_id in resolved.items():
        result = classify_question(question)
        assert result.answer_kind == "value", (question, result)
        assert metric_id in result.metric_ids, (question, result)
    for question in (
        "Cash suppliers ko ada karne ke baad kitni bachi?",
        "Revenue per share kitna hai?",
        "What share of sales was left?",
    ):
        result = classify_question(question)
        assert result.answer_kind == "clarification", (question, result)
        assert result.metric_ids == () and result.line_item_keys == ()
