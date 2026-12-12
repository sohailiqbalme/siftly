#!/usr/bin/env python3
"""Analyse the NFR-6 user-study results sheet (stdlib only).

Input: one CSV row per participant, using the columns of
``docs/05-quality/user-study-kit/timing-sheet.csv``:

    participant_code, group, company_ticker,
    task1_without_help .. task6_without_help   (1 = finished with no help,
                                                0 = attempted, not finished
                                                without help, blank = not
                                                attempted)
    system_seconds, byhand_seconds            (blank = not recorded)
    pre_score, post_score                     (0-10, blank = missing)
    q1 .. q5                                  (Likert 1-5, blank = missing)

Extra columns (for example the two open questionnaire answers from a
Google Form export) are ignored. No name column is expected or wanted:
participants are identified by code only.

Statistics, and why:
- Completion without help, median times, median pre/post gain and Likert
  medians are reported with their denominators and missing counts.
  Medians (not means) are the headline for times and Likert items
  because both are skewed/ordinal and the planned sample is small
  (10-15); a mean is shown beside the gain only as a secondary figure.
- Pre/post change within a group: Wilcoxon signed-rank test (paired,
  ordinal-friendly, no normality assumption), exact by enumerating sign
  assignments for the planned sample size.
- Two-group comparison (system vs comparison website), when both groups
  are present: Mann-Whitney U test for per-participant completion
  proportion, gain and system time (independent groups, ordinal/skewed
  outcomes, small n; exact by enumerating group assignments when the
  number of combinations is manageable, otherwise a tie-corrected
  normal approximation), with the rank-biserial correlation as the
  effect size. Fisher's exact test is also reported for the pooled
  task-level completion counts, with the caveat that tasks are clustered
  within participants, so the per-participant Mann-Whitney result is the
  one to quote.
- No result here is investment advice, a score or a ranking of
  companies; the study measures whether people can find and understand
  figures and their evidence.

If the input filename contains "synthetic", a TEST ONLY banner is
printed at the top and bottom of the report: those numbers come from
invented test rows and must never be reported as study results.

Usage:
    python3 analysis/user_study_analysis.py results.csv
    python3 analysis/user_study_analysis.py results.csv --output report.txt
"""

from __future__ import annotations

import argparse
import csv
import itertools
import math
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path

TASK_COLUMNS = [f"task{i}_without_help" for i in range(1, 7)]
LIKERT_COLUMNS = [f"q{i}" for i in range(1, 6)]
GROUPS = ("system", "comparison")
TRUE_TOKENS = {"1", "yes", "y", "true"}
FALSE_TOKENS = {"0", "no", "n", "false"}
EXACT_COMBINATION_LIMIT = 200_000


class StudyDataError(ValueError):
    """Raised when the results sheet cannot be analysed as recorded."""


@dataclass
class Participant:
    code: str
    group: str
    tasks: list[bool | None] = field(default_factory=list)
    system_seconds: float | None = None
    byhand_seconds: float | None = None
    pre_score: float | None = None
    post_score: float | None = None
    likert: list[int | None] = field(default_factory=list)

    @property
    def gain(self) -> float | None:
        if self.pre_score is None or self.post_score is None:
            return None
        return self.post_score - self.pre_score

    @property
    def completion_proportion(self) -> float | None:
        attempted = [t for t in self.tasks if t is not None]
        if not attempted:
            return None
        return sum(attempted) / len(attempted)


def _blank(value: str | None) -> bool:
    return value is None or value.strip() == ""


def _parse_task(value: str | None, code: str, column: str) -> bool | None:
    if _blank(value):
        return None
    token = (value or "").strip().lower()
    if token in TRUE_TOKENS:
        return True
    if token in FALSE_TOKENS:
        return False
    raise StudyDataError(
        f"{code}: {column}={value!r} is not 1/0/yes/no (blank = not attempted)"
    )


def _parse_number(
    value: str | None,
    code: str,
    column: str,
    *,
    minimum: float,
    maximum: float | None = None,
    exclusive_minimum: bool = False,
) -> float | None:
    if _blank(value):
        return None
    try:
        number = float((value or "").strip())
    except ValueError:
        raise StudyDataError(f"{code}: {column}={value!r} is not a number") from None
    too_low = number <= minimum if exclusive_minimum else number < minimum
    if too_low or (maximum is not None and number > maximum):
        bound = f"> {minimum:g}" if exclusive_minimum else f">= {minimum:g}"
        if maximum is not None:
            bound += f" and <= {maximum:g}"
        raise StudyDataError(f"{code}: {column}={number:g} is outside {bound}")
    return number


def _parse_likert(value: str | None, code: str, column: str) -> int | None:
    number = _parse_number(value, code, column, minimum=1, maximum=5)
    if number is None:
        return None
    if number != int(number):
        raise StudyDataError(f"{code}: {column}={value!r} is not a whole number 1-5")
    return int(number)


def load_participants(path: Path) -> list[Participant]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise StudyDataError("the sheet has no header row")
        missing = [c for c in ("participant_code", "group") if c not in reader.fieldnames]
        if missing:
            raise StudyDataError(f"the sheet is missing required column(s): {missing}")
        participants: list[Participant] = []
        seen: set[str] = set()
        for row in reader:
            code = (row.get("participant_code") or "").strip()
            if not code:
                continue  # tolerate trailing blank lines in form exports
            if code in seen:
                raise StudyDataError(f"duplicate participant_code: {code}")
            seen.add(code)
            group = (row.get("group") or "").strip().lower()
            if group not in GROUPS:
                raise StudyDataError(
                    f"{code}: group={group!r} is not one of {GROUPS}"
                )
            participants.append(
                Participant(
                    code=code,
                    group=group,
                    tasks=[_parse_task(row.get(c), code, c) for c in TASK_COLUMNS],
                    system_seconds=_parse_number(
                        row.get("system_seconds"),
                        code,
                        "system_seconds",
                        minimum=0,
                        exclusive_minimum=True,
                    ),
                    byhand_seconds=_parse_number(
                        row.get("byhand_seconds"),
                        code,
                        "byhand_seconds",
                        minimum=0,
                        exclusive_minimum=True,
                    ),
                    pre_score=_parse_number(
                        row.get("pre_score"), code, "pre_score", minimum=0, maximum=10
                    ),
                    post_score=_parse_number(
                        row.get("post_score"),
                        code,
                        "post_score",
                        minimum=0,
                        maximum=10,
                    ),
                    likert=[_parse_likert(row.get(c), code, c) for c in LIKERT_COLUMNS],
                )
            )
    if not participants:
        raise StudyDataError("the sheet contains no participant rows")
    return participants


def _median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def _fmt(value: float | None, digits: int = 1) -> str:
    return "not recorded" if value is None else f"{value:.{digits}f}"


def _ranks(values: list[float]) -> list[float]:
    """Average ranks (1-based), ties sharing the mean rank."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        average = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = average
        i = j + 1
    return ranks


def wilcoxon_signed_rank(differences: list[float]) -> tuple[int, float, float | None]:
    """Exact two-sided Wilcoxon signed-rank test.

    Returns (non-zero pairs, W+ statistic, p-value or None when there is
    nothing to test). Exact by enumerating all sign assignments; the
    planned sample (<=15 per group) keeps this trivial.
    """
    nonzero = [d for d in differences if d != 0]
    if not nonzero:
        return 0, 0.0, None
    ranks = _ranks([abs(d) for d in nonzero])
    w_plus = sum(r for r, d in zip(ranks, nonzero, strict=True) if d > 0)
    total = sum(ranks)
    observed_deviation = abs(w_plus - total / 2)
    extreme = 0
    assignments = 0
    for signs in itertools.product((0, 1), repeat=len(nonzero)):
        assignments += 1
        w = sum(r for r, s in zip(ranks, signs, strict=True) if s)
        if abs(w - total / 2) >= observed_deviation - 1e-9:
            extreme += 1
    return len(nonzero), w_plus, extreme / assignments


def mann_whitney_u(
    group_a: list[float], group_b: list[float]
) -> tuple[float, float | None, str]:
    """Two-sided Mann-Whitney U for group A, with p-value and method.

    Exact by enumerating which pooled ranks belong to group A when the
    combination count is manageable; otherwise a tie-corrected normal
    approximation with continuity correction.
    """
    if not group_a or not group_b:
        return 0.0, None, "not enough data"
    pooled = group_a + group_b
    ranks = _ranks(pooled)
    n_a, n_b = len(group_a), len(group_b)
    rank_sum_a = sum(ranks[:n_a])
    u_a = rank_sum_a - n_a * (n_a + 1) / 2
    expected = n_a * n_b / 2
    combinations = math.comb(len(pooled), n_a)
    if combinations <= EXACT_COMBINATION_LIMIT:
        extreme = 0
        for chosen in itertools.combinations(range(len(pooled)), n_a):
            u = sum(ranks[i] for i in chosen) - n_a * (n_a + 1) / 2
            if abs(u - expected) >= abs(u_a - expected) - 1e-9:
                extreme += 1
        return u_a, extreme / combinations, "exact"
    # Tie-corrected normal approximation.
    tie_term = 0.0
    for value in set(pooled):
        count = pooled.count(value)
        tie_term += count**3 - count
    n = len(pooled)
    variance = (n_a * n_b / 12) * ((n + 1) - tie_term / (n * (n - 1)))
    if variance <= 0:
        return u_a, None, "normal approximation (zero variance)"
    z = (abs(u_a - expected) - 0.5) / math.sqrt(variance)
    p_value = math.erfc(max(z, 0.0) / math.sqrt(2))
    return u_a, min(p_value, 1.0), "normal approximation, tie-corrected"


def fisher_exact_2x2(a: int, b: int, c: int, d: int) -> float:
    """Two-sided Fisher exact p-value for [[a, b], [c, d]]."""
    row1, row2 = a + b, c + d
    col1 = a + c
    total = row1 + row2

    def probability(x: int) -> float:
        return (
            math.comb(row1, x) * math.comb(row2, col1 - x) / math.comb(total, col1)
        )

    observed = probability(a)
    low = max(0, col1 - row2)
    high = min(row1, col1)
    return sum(
        p
        for x in range(low, high + 1)
        if (p := probability(x)) <= observed + 1e-12
    )


def _completion_counts(participants: list[Participant]) -> tuple[int, int]:
    attempted = [t for p in participants for t in p.tasks if t is not None]
    return sum(attempted), len(attempted)


def _group_report(name: str, participants: list[Participant]) -> list[str]:
    lines = [f"## Group: {name} (n={len(participants)} participants)", ""]
    done, attempted = _completion_counts(participants)
    if attempted:
        rate = done / attempted
        lines.append(
            f"- Tasks finished without help: {done}/{attempted} "
            f"({rate:.1%} of attempted tasks)"
        )
        if name == "system":
            verdict = "meets" if rate >= 0.80 else "does not meet"
            lines.append(
                f"- NFR-6 bar (>=80% of set tasks finished with no help): "
                f"{verdict} the bar on these recorded tasks"
            )
    else:
        lines.append("- Tasks finished without help: no attempted tasks recorded")
    for index, column in enumerate(TASK_COLUMNS, start=1):
        values = [p.tasks[index - 1] for p in participants]
        tried = [v for v in values if v is not None]
        if tried:
            lines.append(
                f"  - Task {index} ({column}): {sum(tried)}/{len(tried)} "
                f"without help"
            )
        else:
            lines.append(f"  - Task {index} ({column}): not attempted/recorded")

    system_times = [p.system_seconds for p in participants if p.system_seconds]
    byhand_times = [p.byhand_seconds for p in participants if p.byhand_seconds]
    paired = [
        p.byhand_seconds - p.system_seconds
        for p in participants
        if p.system_seconds and p.byhand_seconds
    ]
    lines.append(
        f"- Median task time (tasks 1-3, on the assigned tool): "
        f"{_fmt(_median(system_times))} s "
        f"(n={len(system_times)}, missing={len(participants) - len(system_times)})"
    )
    lines.append(
        f"- Median by-hand time (same figures from the filing): "
        f"{_fmt(_median(byhand_times))} s (n={len(byhand_times)}, "
        f"missing={len(participants) - len(byhand_times)})"
    )
    lines.append(
        f"- Median paired difference (by-hand minus system): "
        f"{_fmt(_median(paired))} s (n={len(paired)} pairs; positive = "
        f"assigned tool faster on the median pair)"
    )

    pre = [p.pre_score for p in participants if p.pre_score is not None]
    post = [p.post_score for p in participants if p.post_score is not None]
    gains = [p.gain for p in participants if p.gain is not None]
    lines.append(
        f"- Pre-test median: {_fmt(_median(pre))}/10 (n={len(pre)}); "
        f"post-test median: {_fmt(_median(post))}/10 (n={len(post)})"
    )
    if gains:
        n_pairs, w_plus, p_value = wilcoxon_signed_rank(gains)
        mean_gain = statistics.fmean(gains)
        test_text = (
            f"Wilcoxon signed-rank W+={w_plus:g}, p={p_value:.3f} "
            f"({n_pairs} non-zero pairs, exact)"
            if p_value is not None
            else "Wilcoxon signed-rank not applicable (all gains zero)"
        )
        lines.append(
            f"- Pre/post gain (post minus pre): median {_fmt(_median(gains))}, "
            f"mean {mean_gain:.2f} (n={len(gains)} paired); {test_text}"
        )
    else:
        lines.append("- Pre/post gain: no paired pre/post scores recorded")

    lines.append("- Questionnaire (1 = strongly disagree, 5 = strongly agree):")
    for index, column in enumerate(LIKERT_COLUMNS, start=1):
        values = [
            p.likert[index - 1] for p in participants if p.likert[index - 1] is not None
        ]
        if values:
            counts = {score: values.count(score) for score in range(1, 6)}
            distribution = ", ".join(f"{s}:{counts[s]}" for s in range(1, 6))
            lines.append(
                f"  - {column}: median {_fmt(_median([float(v) for v in values]))} "
                f"(n={len(values)}, missing={len(participants) - len(values)}; "
                f"distribution {distribution})"
            )
        else:
            lines.append(f"  - {column}: no answers recorded")
    lines.append("")
    return lines


def _comparison_report(
    system: list[Participant], comparison: list[Participant]
) -> list[str]:
    lines = [
        "## Two-group comparison (system vs comparison website)",
        "",
        "Test choice: Mann-Whitney U (independent groups; completion "
        "proportion, gain and time are ordinal/skewed and n is small, so "
        "a t-test's normality assumption is not defensible). Exact "
        "p-values by enumeration where feasible. Rank-biserial r is the "
        "effect size (positive favours the system group). Fisher's exact "
        "test on pooled task counts is shown second because tasks are "
        "clustered within participants.",
        "",
    ]
    measures: list[tuple[str, list[float], list[float], bool]] = [
        (
            "per-participant completion proportion",
            [p.completion_proportion for p in system if p.completion_proportion is not None],
            [
                p.completion_proportion
                for p in comparison
                if p.completion_proportion is not None
            ],
            False,
        ),
        (
            "pre/post gain",
            [p.gain for p in system if p.gain is not None],
            [p.gain for p in comparison if p.gain is not None],
            False,
        ),
        (
            "task time in seconds (lower is faster)",
            [p.system_seconds for p in system if p.system_seconds],
            [p.system_seconds for p in comparison if p.system_seconds],
            True,
        ),
    ]
    for label, values_a, values_b, lower_is_better in measures:
        if not values_a or not values_b:
            lines.append(f"- {label}: not enough recorded data in both groups")
            continue
        u_stat, p_value, method = mann_whitney_u(values_a, values_b)
        effect = 2 * u_stat / (len(values_a) * len(values_b)) - 1
        if lower_is_better:
            effect = -effect  # report so positive still favours system
        p_text = f"{p_value:.3f}" if p_value is not None else "not available"
        lines.append(
            f"- {label}: system median {_fmt(_median(values_a), 2)} "
            f"(n={len(values_a)}), comparison median "
            f"{_fmt(_median(values_b), 2)} (n={len(values_b)}); "
            f"Mann-Whitney U={u_stat:g}, p={p_text} ({method}), "
            f"rank-biserial r={effect:.2f}"
        )
    done_a, tried_a = _completion_counts(system)
    done_b, tried_b = _completion_counts(comparison)
    if tried_a and tried_b:
        p_value = fisher_exact_2x2(done_a, tried_a - done_a, done_b, tried_b - done_b)
        lines.append(
            f"- Pooled task completion: system {done_a}/{tried_a}, "
            f"comparison {done_b}/{tried_b}; Fisher exact p={p_value:.3f} "
            f"(clustered tasks - quote the per-participant result above)"
        )
    lines.append(
        "- With 10-15 participants in total, treat p-values as "
        "descriptive: report medians, denominators and effect sizes, and "
        "do not claim a proven difference from a non-significant result."
    )
    lines.append("")
    return lines


def analyse(path: Path) -> str:
    participants = load_participants(path)
    synthetic = "synthetic" in path.name.lower()
    banner = (
        "TEST ONLY - SYNTHETIC DATA: this file contains invented test "
        "rows. These numbers are NOT study results and must never be "
        "reported as such."
    )
    lines: list[str] = []
    if synthetic:
        lines += [banner, ""]
    lines += [
        "# User-study analysis (NFR-6)",
        "",
        f"Input file: {path.name}; participants recorded: {len(participants)} "
        f"(codes only, no names). Blank cells are missing/not attempted "
        f"and stay out of denominators; missing counts are shown.",
        "",
    ]
    by_group = {
        group: [p for p in participants if p.group == group] for group in GROUPS
    }
    for group in GROUPS:
        if by_group[group]:
            lines += _group_report(group, by_group[group])
    if by_group["system"] and by_group["comparison"]:
        lines += _comparison_report(by_group["system"], by_group["comparison"])
    elif by_group["system"]:
        lines += [
            "No comparison group was recorded, so no two-group test was run.",
            "",
        ]
    if synthetic:
        lines += [banner, ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv_path", type=Path, help="results sheet CSV")
    parser.add_argument(
        "--output", type=Path, default=None, help="also write the report here"
    )
    args = parser.parse_args(argv)
    try:
        report = analyse(args.csv_path)
    except (StudyDataError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(report)
    if args.output is not None:
        args.output.write_text(report + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
