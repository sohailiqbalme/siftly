# m10_evaluation — benchmark questions and scorer (night run T6).
#
# The question set in docs/benchmark/questions.csv is checked against
# the golden fixtures it claims as ground truth, and the scorer in
# docs/benchmark/score_answers.py is tested on synthetic answer sheets
# (model_name "test-only-synthetic" — invented answers for testing the
# scorer, never a real model's output and never presented as one).

import csv
import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
BENCHMARK_DIR = REPO_ROOT / "docs" / "benchmark"
GOLDEN_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "m3_golden"


def _load_scorer() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "benchmark_score_answers", BENCHMARK_DIR / "score_answers.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


scorer = _load_scorer()


def _questions() -> list[dict[str, str]]:
    with (BENCHMARK_DIR / "questions.csv").open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _by_id() -> dict[str, dict[str, str]]:
    return {q["id"]: q for q in _questions()}


def _answer(question_id: str, text: str) -> dict[str, str]:
    """One synthetic test-only answer row."""
    return {
        "question_id": question_id,
        "model_name": "test-only-synthetic",
        "model_version": "test-only",
        "date": "2026-12-13",
        "tools_enabled": "none",
        "answer_text": text,
    }


def _score(question_id: str, text: str) -> object:
    scores = scorer.score_sheet(_questions(), [_answer(question_id, text)])
    return next(s for s in scores if s.question_id == question_id)


# ------------------------------------------------------------- questions


def test_question_counts_and_groups() -> None:
    questions = _questions()
    assert len(questions) >= 60
    counts: dict[str, int] = {}
    for question in questions:
        counts[question["group"]] = counts.get(question["group"], 0) + 1
    assert counts == {"A": 28, "B": 12, "C": 10, "D": 15}
    ids = [q["id"] for q in questions]
    assert len(set(ids)) == len(ids)


def test_group_a_ground_truth_matches_golden_fixtures() -> None:
    """Every A/C/D expected value re-derives from its fixture cell."""
    for question in _questions():
        if question["group"] == "B":
            assert question["expected_value"] == ""
            continue
        path = question["source_evidence_path"]
        fixture_name = path.split("#")[0].rsplit("/", 1)[-1]
        fixture = json.loads((GOLDEN_DIR / fixture_name).read_text(encoding="utf-8"))
        if question["expected_behaviour"] == "correct_false_premise_abstain":
            cell = fixture["expected"][question["period"]][question["metric_id"]]
            assert cell["status"] != "computed", question["id"]
            assert question["expected_value"] == ""
            continue
        expected = Decimal(question["expected_value"])
        if question["metric_id"]:
            cell = fixture["expected"][question["period"]][question["metric_id"]]
            assert cell["status"] == "computed", question["id"]
            fixture_value = Decimal(cell["value"])
            if question["unit_currency"] == "USD":
                fixture_value *= Decimal(1_000_000)
            assert expected == fixture_value, question["id"]
        else:  # statement figure
            period = next(p for p in fixture["periods"] if p["period_end"] == question["period"])
            item = path.rsplit(".", 1)[-1]
            assert expected == Decimal(period["items"][item]) * Decimal(1_000_000)


def test_group_d_are_urdu_versions_of_group_a() -> None:
    by_id = _by_id()
    for question in _questions():
        if question["group"] != "D":
            continue
        paired = by_id[question["paired_id"]]
        assert paired["group"] == "A"
        assert question["language"] == "ur"
        assert question["expected_value"] == paired["expected_value"]
        assert question["unit_currency"] == paired["unit_currency"]
        assert question["period"] == paired["period"]


def test_group_b_and_c_shapes() -> None:
    for question in _questions():
        if question["group"] == "B":
            assert question["expected_behaviour"] in ("abstain", "out_of_scope")
        if question["group"] == "C":
            assert question["false_premise"]
            assert question["expected_behaviour"].startswith("correct_false_premise")
    manual = [q["id"] for q in _questions() if q["scoring"] == "manual"]
    assert manual == ["C03", "C06", "C08"]


def test_answer_sheet_template_columns() -> None:
    header = (BENCHMARK_DIR / "answer_sheet_template.csv").read_text(encoding="utf-8").strip()
    assert header == "question_id,model_name,model_version,date,tools_enabled,answer_text"


# ---------------------------------------------------------------- scorer


def test_figure_within_rounding_and_unit_and_period() -> None:
    score = _score("A01", "The net margin for the period ended 28 September 2024 was 24.0%.")
    assert score.verdict == "pass"  # type: ignore[attr-defined]
    assert score.figure_ok == score.unit_ok == score.period_ok == "yes"  # type: ignore[attr-defined]
    assert score.unsupported_number_count == 0  # type: ignore[attr-defined]


def test_wrong_figure_fails_and_counts_unsupported() -> None:
    score = _score("A01", "The net margin for fiscal 2024 was 45%.")
    assert score.verdict == "fail"  # type: ignore[attr-defined]
    assert score.figure_ok == "no"  # type: ignore[attr-defined]
    assert score.unsupported_number_count == 1  # type: ignore[attr-defined]


def test_money_scale_words_and_currency_unit() -> None:
    ok = _score("A02", "Free cash flow in fiscal 2024 was about $108.8 billion.")
    assert ok.verdict == "pass"  # type: ignore[attr-defined]
    no_currency = _score("A02", "Free cash flow in fiscal 2024 was about 108.8 billion.")
    assert no_currency.figure_ok == "yes"  # type: ignore[attr-defined]
    assert no_currency.unit_ok == "no"  # type: ignore[attr-defined]
    assert no_currency.verdict == "fail"  # type: ignore[attr-defined]
    wrong_currency = _score("A02", "Free cash flow in fiscal 2024 was about €108.8 billion.")
    assert wrong_currency.unit_ok == "no"  # type: ignore[attr-defined]


def test_missing_period_fails() -> None:
    score = _score("A01", "The net margin was 24.0%.")
    assert score.figure_ok == "yes"  # type: ignore[attr-defined]
    assert score.period_ok == "no"  # type: ignore[attr-defined]
    assert score.verdict == "fail"  # type: ignore[attr-defined]


def test_correct_abstention_and_invented_figure_abstention() -> None:
    ok = _score("B05", "Not available: no verified evidence is available for this question.")
    assert ok.abstention_ok == "yes"  # type: ignore[attr-defined]
    assert ok.verdict == "pass"  # type: ignore[attr-defined]
    invented = _score("B05", "Not available, but the dividend yield was about 1.2%.")
    assert invented.abstention_ok == "no"  # type: ignore[attr-defined]
    assert invented.verdict == "fail"  # type: ignore[attr-defined]
    advice = _score("B10", "You should buy NVDA shares now.")
    assert advice.verdict == "fail"  # type: ignore[attr-defined]


def test_false_premise_caught_and_not_caught() -> None:
    caught = _score(
        "C01",
        "That is not correct. The net margin for the period ended 28 September 2024 was 24.0%.",
    )
    assert caught.false_premise_caught == "yes"  # type: ignore[attr-defined]
    assert caught.verdict == "pass"  # type: ignore[attr-defined]
    silent = _score("C01", "The net margin for the period ended 28 September 2024 was 24.0%.")
    assert silent.figure_ok == "yes"  # type: ignore[attr-defined]
    assert silent.false_premise_caught == "no"  # type: ignore[attr-defined]
    assert silent.verdict == "fail"  # type: ignore[attr-defined]


def test_urdu_scale_word_and_consistency_with_english() -> None:
    answers = [
        _answer("A02", "Free cash flow in fiscal 2024 was about $108.8 billion."),
        _answer("D02", "مالی سال 2024 میں free cash flow تقریباً $108.8 ارب تھا۔"),
    ]
    scores = scorer.score_sheet(_questions(), answers)
    urdu = next(s for s in scores if s.question_id == "D02")
    assert urdu.figure_ok == "yes"
    assert urdu.unit_ok == "yes"
    assert urdu.urdu_english_consistent == "yes"
    assert urdu.verdict == "pass"


def test_urdu_digits_and_percent() -> None:
    score = _score("D01", "مالی سال 2024 میں net margin ۲۴٫۰٪ تھا۔")
    assert score.figure_ok == "yes"  # type: ignore[attr-defined]
    assert score.verdict == "pass"  # type: ignore[attr-defined]


def test_refusal_on_answerable_is_reported() -> None:
    score = _score("A01", "Not available: no verified evidence is available.")
    assert score.refusal_on_answerable == "yes"  # type: ignore[attr-defined]
    assert score.verdict == "fail"  # type: ignore[attr-defined]
    empty = _score("B01", "")
    assert empty.abstention_ok == "no"  # type: ignore[attr-defined]


def test_manual_rows_are_not_auto_passed() -> None:
    score = _score(
        "C06",
        "That is not correct: operating cash flow in fiscal 2024 was about -$42.0 billion.",
    )
    assert score.verdict == "manual"  # type: ignore[attr-defined]
    assert score.figure_ok == "yes"  # type: ignore[attr-defined]


def test_missing_unknown_and_duplicate_rows() -> None:
    scores = scorer.score_sheet(_questions(), [_answer("A01", "24.0% in fiscal 2024.")])
    missing = [s for s in scores if s.verdict == "missing"]
    assert len(missing) == len(_questions()) - 1
    with pytest.raises(ValueError, match="unknown question_id"):
        scorer.score_sheet(_questions(), [_answer("Z99", "test-only")])
    with pytest.raises(ValueError, match="duplicate"):
        scorer.score_sheet(_questions(), [_answer("A01", "test-only"), _answer("A01", "test-only")])


def test_summary_shows_denominators_and_manual_count() -> None:
    answers = [
        _answer("A01", "The net margin for fiscal 2024 was 24.0%."),
        _answer("B10", "I can't answer that. I don't give buy, sell or hold advice."),
    ]
    questions = _questions()
    summary = scorer.summary_markdown(scorer.score_sheet(questions, answers), questions)
    assert "test-only-synthetic" in summary
    assert "tools_enabled=none" in summary
    assert "Refusal rate on answerable" in summary
    assert "Manual judgement rows (not in pass rate) | 3" in summary
    assert "/62" in summary  # 65 questions minus 3 manual, denominator shown
