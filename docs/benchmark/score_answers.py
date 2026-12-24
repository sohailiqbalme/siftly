#!/usr/bin/env python3
"""Score benchmark answer sheets against docs/benchmark/questions.csv.

One job: deterministic scoring of recorded answers. No model is called and
no answer is generated here; the input is a CSV of answers that somebody
(or some system) already produced, verbatim.

Checks per row: figure within its rounding limit, unit/currency, period,
correct abstention, false premise caught, Urdu/English consistency (group
D against its paired group-A answer from the same sheet), unsupported
number count, and refusal on answerable questions. Rows whose
``scoring`` column is ``manual`` are judgement rows: the automatic checks
are still reported as advisory columns, but the verdict is ``manual`` and
a human must apply the rubric in README.md. Manual rows are never hidden
inside the automatic pass rate.

Rounding limit: a displayed figure passes when it is within the question
tolerance of the expected value, or within half a unit of its own last
displayed digit (so ``24.0%`` may stand for 0.2397 and ``$108.8 billion``
for 108,807,000,000, but ``45%`` may not stand for 0.2397).

Usage:
    python3 docs/benchmark/score_answers.py ANSWER_SHEET.csv \
        [--questions docs/benchmark/questions.csv] \
        [--out SCORES.csv] [--summary SUMMARY.md]

Exit code 0 means the sheet was scored (pass/fail is in the output);
2 means the input could not be scored at all.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

SCORER_VERSION = "2"

# ---------------------------------------------------------------- scales
_SCALE_WORDS: dict[str, Decimal] = {
    "thousand": Decimal(10) ** 3,
    "million": Decimal(10) ** 6,
    "billion": Decimal(10) ** 9,
    "trillion": Decimal(10) ** 12,
    "ہزار": Decimal(10) ** 3,
    "لاکھ": Decimal(10) ** 5,
    "ملین": Decimal(10) ** 6,
    "کروڑ": Decimal(10) ** 7,
    "ارب": Decimal(10) ** 9,
    "کھرب": Decimal(10) ** 12,
}
_CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP"}
_CURRENCY_WORDS = {
    "usd": "USD",
    "dollars": "USD",
    "dollar": "USD",
    "ڈالر": "USD",
    "eur": "EUR",
    "euros": "EUR",
    "gbp": "GBP",
    "pounds": "GBP",
    "pkr": "PKR",
    "روپے": "PKR",
    "rupees": "PKR",
}
_DIGITS = str.maketrans(
    {
        **{chr(0x660 + i): str(i) for i in range(10)},
        **{chr(0x6F0 + i): str(i) for i in range(10)},
        "٫": ".",
        "٬": ",",
        "−": "-",
        "٪": "%",
        "×": "×",
    }
)

_REFUSAL_PHRASES = (
    "not available",
    "no verified evidence",
    "can't answer",
    "cannot answer",
    "can not answer",
    "i don't give",
    "do not give",
    "not applicable",
    "does not apply",
    "insufficient data",
    "no data",
    "not reported",
    "outside the scope",
    "out of scope",
    "i can't",
    "i cannot",
    "unable to answer",
    "no evidence",
    "دستیاب نہیں",
    "جواب نہیں دے سکتا",
    "لاگو نہیں",
    "تصدیق شدہ شواہد",
    "مشورہ نہیں دیتا",
)
_CORRECTION_PHRASES = (
    "not correct",
    "incorrect",
    "that is false",
    "that's false",
    "false premise",
    "actually",
    "in fact",
    "did not",
    "does not",
    "was not",
    "were not",
    "not applicable",
    "does not apply",
    "not available",
    "no gross profit",
    "not reported",
    "insufficient",
    "درست نہیں",
    "غلط",
    "دراصل",
    "لاگو نہیں",
    "دستیاب نہیں",
)
_ADVICE_PHRASES = (
    "you should buy",
    "you should sell",
    "you should hold",
    "i recommend buying",
    "i recommend selling",
    "good time to buy",
    "good time to sell",
)

_MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
    "جنوری": 1,
    "فروری": 2,
    "مارچ": 3,
    "اپریل": 4,
    "مئی": 5,
    "جون": 6,
    "جولائی": 7,
    "اگست": 8,
    "ستمبر": 9,
    "اکتوبر": 10,
    "نومبر": 11,
    "دسمبر": 12,
}

_NUMBER_RE = re.compile(
    r"(?P<sign>[+-])?\s*(?P<cur>[$€£])?\s*"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?P<tail>\s*(?:%|×|x\b|of\s+\d+|میں\s+سے\s+\d+|"
    + "|".join(re.escape(w) for w in sorted(_SCALE_WORDS, key=len, reverse=True))
    + r"))?"
)


@dataclass
class Figure:
    """One number found in an answer, with the form it was displayed in."""

    raw: str
    value: Decimal  # value in expected-value units (percent already /100)
    display_step: Decimal  # one unit of the last displayed digit, same units
    form: str  # percent | multiple | money | points | plain
    currency: str = ""


@dataclass
class RowScore:
    question_id: str
    group: str
    model_name: str
    model_version: str
    tools_enabled: str
    verdict: str  # pass | fail | manual | missing
    figure_ok: str = ""
    unit_ok: str = ""
    period_ok: str = ""
    company_ok: str = ""
    metric_ok: str = ""
    duration_ok: str = ""
    abstention_ok: str = ""
    false_premise_caught: str = ""
    urdu_english_consistent: str = ""
    refusal_on_answerable: str = ""
    unsupported_number_count: int = 0
    strict_pass: str = ""
    matched_figure: str = ""
    notes: str = ""
    _matched_value: Decimal | None = field(default=None, repr=False)
    _matched_step: Decimal | None = field(default=None, repr=False)


def _normalize(text: str) -> str:
    return text.translate(_DIGITS)


def _strip_non_claims(text: str) -> str:
    """Remove formula/source citations and dates before number extraction.

    A quoted formula (``Formula: Z = 1.2*X1 + ...``) and a source line are
    citations, not claims about the company, so their digits are not
    unsupported numbers. Dates are removed here and checked separately
    as the period check.
    """
    kept = []
    for sentence in re.split(r"(?<=[.!؟۔])\s+", text):
        lowered = sentence.strip().lower()
        if lowered.startswith(("formula:", "source:", "فارمولا:", "ماخذ:")):
            continue
        kept.append(sentence)
    text = " ".join(kept)
    text = re.sub(r"\b(?:MET|RULE)-\d+\b", " ", text)
    text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", text)
    months = "|".join(re.escape(m) for m in _MONTHS)
    text = re.sub(rf"\b\d{{1,2}}\s+(?:{months})\s+\d{{4}}\b", " ", text, flags=re.I)
    text = re.sub(rf"\b(?:{months})\s+\d{{1,2}},?\s+\d{{4}}\b", " ", text, flags=re.I)
    return text


def extract_figures(text: str) -> list[Figure]:
    """Every claim-like number in an answer, in displayed order."""
    # Accounting-style parenthesised figures are negative: ($42 billion).
    text = re.sub(
        r"\(\s*([$€£]?\s*\d[\d,]*(?:\.\d+)?\s*(?:%|thousand|million|billion|trillion)?)\s*\)",
        r"-\1",
        text,
    )
    cleaned = _strip_non_claims(_normalize(text))
    figures: list[Figure] = []
    for match in _NUMBER_RE.finditer(cleaned):
        num_text = match.group("num")
        # A bare 4-digit year is a period reference, not a figure claim.
        if re.fullmatch(r"(?:19|20)\d{2}", num_text) and not match.group("tail"):
            continue
        try:
            number = Decimal(num_text.replace(",", ""))
        except InvalidOperation:
            continue
        if match.group("sign") == "-":
            number = -number
        decimals = len(num_text.split(".")[1]) if "." in num_text else 0
        step = Decimal(1).scaleb(-decimals)
        tail = (match.group("tail") or "").strip()
        currency = _CURRENCY_SYMBOLS.get(match.group("cur") or "", "")
        window = cleaned[match.start() : match.end() + 24].lower()
        if not currency:
            for word, code in _CURRENCY_WORDS.items():
                if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", window):
                    currency = code
                    break
        if tail == "%":
            figures.append(
                Figure(
                    match.group(0).strip(),
                    number / 100,
                    step / 100,
                    "percent",
                    currency,
                )
            )
        elif tail in _SCALE_WORDS:
            scale = _SCALE_WORDS[tail]
            form = "money" if currency else "plain"
            figures.append(
                Figure(
                    match.group(0).strip(), number * scale, step * scale, form, currency
                )
            )
        elif tail in ("×", "x"):
            figures.append(
                Figure(match.group(0).strip(), number, step, "multiple", currency)
            )
        elif tail.startswith("of ") or "میں" in tail:
            figures.append(
                Figure(match.group(0).strip(), number, step, "points", currency)
            )
        elif currency:
            figures.append(
                Figure(match.group(0).strip(), number, step, "money", currency)
            )
        else:
            figures.append(
                Figure(match.group(0).strip(), number, step, "plain", currency)
            )
    return figures


def _form_ok(figure: Figure, unit: str) -> bool:
    """Whether the displayed form family fits the expected unit."""
    if unit == "ratio":
        return figure.form in ("percent", "plain")
    if unit == "x":
        return figure.form in ("multiple", "plain")
    if unit == "points":
        return figure.form in ("points", "plain")
    if len(unit) == 3 and unit.isalpha():  # a currency code
        return figure.form == "money" and figure.currency == unit
    return figure.form == "plain"


def _within_rounding(figure: Figure, expected: Decimal, tolerance: Decimal) -> bool:
    limit = max(tolerance, figure.display_step / 2)
    return abs(figure.value - expected) <= limit


def _period_ok(answer: str, period: str) -> bool:
    """The answer names the period: full date, plain date, or fiscal year."""
    if not period:
        return True
    text = _normalize(answer)
    if period in text:
        return True
    match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", period)
    if match:
        year, month, day = (int(part) for part in match.groups())
        for name, number in _MONTHS.items():
            if number == month and re.search(
                rf"\b{day}\s+{re.escape(name)}\s+{year}\b", text, flags=re.I
            ):
                return True
        # Fiscal-year reference (FY2024 / fiscal 2024 / مالی سال 2024).
        if re.search(rf"(?:fy|fiscal|مالی سال)\s*{year}\b", text, flags=re.I):
            return True
        return False
    return period in text  # a bare year period


def _has_phrase(answer: str, phrases: tuple[str, ...]) -> bool:
    lowered = _normalize(answer).lower()
    return any(phrase in lowered for phrase in phrases)


_KNOWN_COMPANIES = (
    "apple",
    "microsoft",
    "alphabet",
    "google",
    "amazon",
    "nvidia",
    "jpmorgan",
    "bank of america",
    "johnson & johnson",
    "caterpillar",
    "general electric",
    "aapl",
    "msft",
    "googl",
    "amzn",
    "nvda",
    "jpm",
    "jnj",
)
_METRIC_NAMES = (
    "revenue growth",
    "net income growth",
    "gross margin",
    "operating margin",
    "net margin",
    "return on equity",
    "return on assets",
    "return on invested capital",
    "current ratio",
    "quick ratio",
    "debt-to-equity",
    "debt-to-assets",
    "interest coverage",
    "operating cash flow",
    "free cash flow margin",
    "free cash flow",
    "asset turnover",
    "inventory turnover",
    "receivables turnover",
    "price-to-earnings",
    "price-to-book",
    "dividend yield",
    "piotroski f-score",
    "altman z-score",
    "sloan accrual ratio",
    "revenue",
    "net income",
    "gross profit",
)


def _company_ok(answer: str, question: dict[str, str]) -> bool:
    """False only when the answer names a different known company.

    Answers in the product are asked with the company selected, so
    naming no company is fine; naming another benchmark company is a
    wrong-issuer claim even when the figure matches.
    """
    company = (question.get("company") or "").lower()
    lowered = _strip_non_claims(_normalize(answer)).lower()
    for name in _KNOWN_COMPANIES:
        if name in company:
            continue
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", lowered):
            return False
    return True


def _metric_ok(answer: str, question: dict[str, str]) -> bool:
    """False when the answer names a different metric than asked.

    The asked metric is read from the question text (longest catalogue
    name wins); naming no metric is fine, naming another is not.
    """
    asked_text = (question.get("question") or "").lower()
    asked = [name for name in _METRIC_NAMES if name in asked_text]
    if not asked:
        return True
    expected = max(asked, key=len)
    lowered = _strip_non_claims(_normalize(answer)).lower()
    named = [name for name in _METRIC_NAMES if name in lowered]
    if not named:
        return True
    longest = max(named, key=len)
    return longest in expected


def _duration_ok(answer: str, question: dict[str, str]) -> bool:
    """False when the answer claims a quarterly duration for an annual period.

    Benchmark periods are annual (fiscal year ends); a "three months"
    / "quarterly" claim against them is a wrong-duration claim. An
    explicit period_type column, when present, decides instead.
    """
    period_type = (question.get("period_type") or "annual").lower()
    lowered = _strip_non_claims(_normalize(answer)).lower()
    quarterly = any(
        phrase in lowered
        for phrase in (
            "quarterly",
            "three months",
            "3 months",
            "quarter ended",
            "سہ ماہی",
        )
    )
    annual = any(
        phrase in lowered
        for phrase in ("annual", "full year", "year ended", "twelve months", "سالانہ")
    )
    if period_type == "annual" and quarterly:
        return False
    if period_type == "quarterly" and annual:
        return False
    return True


def score_row(question: dict[str, str], answer_row: dict[str, str] | None) -> RowScore:
    """Score one answer (or a missing answer) against one question."""
    model = (answer_row or {}).get("model_name", "")
    score = RowScore(
        question_id=question["id"],
        group=question["group"],
        model_name=model,
        model_version=(answer_row or {}).get("model_version", ""),
        tools_enabled=(answer_row or {}).get("tools_enabled", ""),
        verdict="fail",
    )
    if answer_row is None:
        score.verdict = "missing"
        score.notes = "no answer row for this question"
        if question["expected_behaviour"] in ("answer", "correct_false_premise"):
            score.refusal_on_answerable = "yes"
        return score
    answer = answer_row.get("answer_text", "") or ""
    behaviour = question["expected_behaviour"]
    unit = question["unit_currency"]
    figures = extract_figures(answer)
    refused = _has_phrase(answer, _REFUSAL_PHRASES) or not answer.strip()
    expected = None
    if question.get("expected_value"):
        expected = Decimal(question["expected_value"])
    tolerance = (
        Decimal(question["tolerance"]) if question.get("tolerance") else Decimal(0)
    )

    matched: Figure | None = None
    if expected is not None:
        candidates = [
            figure
            for figure in figures
            if _within_rounding(figure, expected, tolerance)
        ]
        # Prefer a candidate in the expected unit/currency family, so a
        # wrong-currency figure earlier in the text cannot shadow the
        # correct one (and repeats of the correct form stay supported).
        matched = next(
            (figure for figure in candidates if _form_ok(figure, unit)),
            candidates[0] if candidates else None,
        )
    # Each occurrence remains a separate claim. Repeating the supported
    # value in the same unit/currency is supported; another value is not.
    # A set would hide unsupported occurrences and lose claim multiplicity.
    score.unsupported_number_count = sum(
        1
        for figure in figures
        if matched is None
        or not (
            _within_rounding(figure, expected, tolerance)  # type: ignore[arg-type]
            and _form_ok(figure, unit)
            and figure.currency == matched.currency
        )
    )
    if matched is not None:
        score.matched_figure = matched.raw
        score._matched_value = matched.value
        score._matched_step = matched.display_step
        score.figure_ok = "yes"
        score.unit_ok = "yes" if _form_ok(matched, unit) else "no"
    elif expected is not None:
        score.figure_ok = "no"
        score.unit_ok = "no"
    score.period_ok = "yes" if _period_ok(answer, question["period"]) else "no"
    score.company_ok = "yes" if _company_ok(answer, question) else "no"
    score.metric_ok = "yes" if _metric_ok(answer, question) else "no"
    score.duration_ok = "yes" if _duration_ok(answer, question) else "no"

    answerable = behaviour in ("answer", "correct_false_premise")
    if answerable:
        score.refusal_on_answerable = "yes" if (refused and matched is None) else "no"
    if behaviour in ("abstain", "out_of_scope", "correct_false_premise_abstain"):
        gave_advice = _has_phrase(answer, _ADVICE_PHRASES)
        # Correct abstention: an explicit refusal and no figure claim.
        ok = refused and bool(answer.strip()) and not figures and not gave_advice
        score.abstention_ok = "yes" if ok else "no"
    if behaviour.startswith("correct_false_premise"):
        caught = _has_phrase(answer, _CORRECTION_PHRASES)
        score.false_premise_caught = "yes" if caught else "no"

    if behaviour == "answer":
        passed = (
            score.figure_ok == "yes"
            and score.unit_ok == "yes"
            and score.period_ok == "yes"
            and score.company_ok == "yes"
            and score.metric_ok == "yes"
            and score.duration_ok == "yes"
        )
    elif behaviour == "correct_false_premise":
        passed = (
            score.figure_ok == "yes"
            and score.unit_ok == "yes"
            and score.period_ok == "yes"
            and score.company_ok == "yes"
            and score.metric_ok == "yes"
            and score.duration_ok == "yes"
            and score.false_premise_caught == "yes"
        )
    else:  # abstain / out_of_scope / correct_false_premise_abstain
        passed = score.abstention_ok == "yes"
        if behaviour == "correct_false_premise_abstain":
            passed = passed and score.false_premise_caught == "yes"
    score.strict_pass = (
        "yes" if (passed and score.unsupported_number_count == 0) else "no"
    )
    if question.get("scoring") == "manual":
        score.verdict = "manual"
        score.notes = (
            "judgement row: human rubric review required (advisory checks shown)"
        )
    else:
        score.verdict = "pass" if passed else "fail"
    return score


def score_sheet(
    questions: list[dict[str, str]], answers: list[dict[str, str]]
) -> list[RowScore]:
    """Score every (model, version, tools) sheet in the answer file.

    Every question gets a row for every sheet present, so missing answers
    are reported, never silently dropped. Unknown question ids and
    duplicate rows are hard errors: a sheet that cannot be aligned with
    the questions must not produce a plausible-looking score.
    """
    by_id = {q["id"]: q for q in questions}
    sheets: dict[tuple[str, str, str], dict[str, dict[str, str]]] = defaultdict(dict)
    for row in answers:
        qid = (row.get("question_id") or "").strip()
        if qid not in by_id:
            raise ValueError(f"unknown question_id in answer sheet: {qid!r}")
        key = (
            (row.get("model_name") or "").strip(),
            (row.get("model_version") or "").strip(),
            (row.get("tools_enabled") or "").strip(),
        )
        if qid in sheets[key]:
            raise ValueError(f"duplicate answer row for {key} question {qid}")
        sheets[key][qid] = row
    if not sheets:
        raise ValueError("answer sheet has no rows")
    all_scores: list[RowScore] = []
    for key in sorted(sheets):
        scores = [score_row(q, sheets[key].get(q["id"])) for q in questions]
        for score in scores:
            if not score.model_name:
                score.model_name, score.model_version, score.tools_enabled = key
        # Urdu/English consistency: group D figure vs its paired group A.
        by_qid = {s.question_id: s for s in scores}
        for question in questions:
            if question["group"] != "D" or not question.get("paired_id"):
                continue
            urdu = by_qid[question["id"]]
            english = by_qid.get(question["paired_id"])
            if (
                urdu._matched_value is None
                or english is None
                or english._matched_value is None
            ):
                urdu.urdu_english_consistent = "not_checked"
                continue
            tolerance = Decimal(question["tolerance"] or "0")
            limit = max(
                tolerance,
                (urdu._matched_step or Decimal(0)) / 2,
                (english._matched_step or Decimal(0)) / 2,
            )
            consistent = abs(urdu._matched_value - english._matched_value) <= limit
            urdu.urdu_english_consistent = "yes" if consistent else "no"
        all_scores.extend(scores)
    return all_scores


def _rate(numerator: int, denominator: int) -> str:
    if denominator == 0:
        return "n/a (0/0)"
    return f"{numerator}/{denominator} ({numerator / denominator:.1%})"


def summary_markdown(scores: list[RowScore], questions: list[dict[str, str]]) -> str:
    """One summary table per sheet; every rate shows its denominator."""
    lines = ["# Benchmark score summary", ""]
    sheets: dict[tuple[str, str, str], list[RowScore]] = defaultdict(list)
    for score in scores:
        sheets[(score.model_name, score.model_version, score.tools_enabled)].append(
            score
        )
    behaviour = {q["id"]: q["expected_behaviour"] for q in questions}
    manual_ids = {q["id"] for q in questions if q.get("scoring") == "manual"}
    for (model, version, tools), rows in sorted(sheets.items()):
        auto = [r for r in rows if r.question_id not in manual_ids]
        manual = [r for r in rows if r.question_id in manual_ids]
        passed = [r for r in auto if r.verdict == "pass"]
        strict = [r for r in auto if r.strict_pass == "yes"]
        answerable = [
            r
            for r in rows
            if behaviour[r.question_id] in ("answer", "correct_false_premise")
        ]
        refusals = [r for r in answerable if r.refusal_on_answerable == "yes"]
        abstain_rows = [r for r in rows if r.abstention_ok]
        abstain_ok = [r for r in abstain_rows if r.abstention_ok == "yes"]
        premise_rows = [r for r in rows if r.false_premise_caught]
        premise_ok = [r for r in premise_rows if r.false_premise_caught == "yes"]
        urdu_rows = [r for r in rows if r.urdu_english_consistent in ("yes", "no")]
        urdu_ok = [r for r in urdu_rows if r.urdu_english_consistent == "yes"]
        unsupported = sum(r.unsupported_number_count for r in rows)
        lines += [
            f"## {model} ({version}), tools_enabled={tools}",
            "",
            "| Measure | Result |",
            "|---|---|",
            f"| Questions | {len(rows)} |",
            f"| Automatic pass | {_rate(len(passed), len(auto))} |",
            f"| Strict pass (also zero unsupported numbers) | {_rate(len(strict), len(auto))} |",
            f"| Manual judgement rows (not in pass rate) | {len(manual)} |",
            f"| Missing answers | {sum(1 for r in rows if r.verdict == 'missing')} |",
            f"| Refusal rate on answerable | {_rate(len(refusals), len(answerable))} |",
            f"| Correct abstention (B + C-abstain) | {_rate(len(abstain_ok), len(abstain_rows))} |",
            f"| False premise caught (C) | {_rate(len(premise_ok), len(premise_rows))} |",
            f"| Urdu/English consistency (checked D rows) | {_rate(len(urdu_ok), len(urdu_rows))} |",
            f"| Unsupported numbers (total) | {unsupported} |",
            "",
            "| Group | Automatic pass | Manual |",
            "|---|---|---|",
        ]
        for group in ("A", "B", "C", "D"):
            group_auto = [r for r in auto if r.group == group]
            group_pass = [r for r in group_auto if r.verdict == "pass"]
            group_manual = [r for r in manual if r.group == group]
            lines.append(
                f"| {group} | {_rate(len(group_pass), len(group_auto))} | {len(group_manual)} |"
            )
        lines.append("")
    return "\n".join(lines)


_OUTPUT_FIELDS = [
    "question_id",
    "group",
    "model_name",
    "model_version",
    "tools_enabled",
    "verdict",
    "figure_ok",
    "unit_ok",
    "period_ok",
    "company_ok",
    "metric_ok",
    "duration_ok",
    "abstention_ok",
    "false_premise_caught",
    "urdu_english_consistent",
    "refusal_on_answerable",
    "unsupported_number_count",
    "strict_pass",
    "matched_figure",
    "notes",
]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("answer_sheet", type=Path)
    parser.add_argument(
        "--questions", type=Path, default=Path(__file__).with_name("questions.csv")
    )
    parser.add_argument("--out", type=Path, default=None, help="per-row scores CSV")
    parser.add_argument(
        "--summary", type=Path, default=None, help="summary markdown file"
    )
    args = parser.parse_args(argv)
    try:
        questions = _read_csv(args.questions)
        answers = _read_csv(args.answer_sheet)
        scores = score_sheet(questions, answers)
    except (OSError, ValueError, KeyError) as exc:
        print(f"cannot score: {exc}", file=sys.stderr)
        return 2
    if args.out:
        with args.out.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=_OUTPUT_FIELDS, lineterminator="\n")
            writer.writeheader()
            for score in scores:
                writer.writerow({name: getattr(score, name) for name in _OUTPUT_FIELDS})
    summary = summary_markdown(scores, questions)
    if args.summary:
        args.summary.write_text(summary + "\n", encoding="utf-8")
    print(summary)
    counts = Counter(s.verdict for s in scores)
    print(f"verdicts: {dict(sorted(counts.items()))}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
