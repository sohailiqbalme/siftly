# m10_evaluation — NFR-6 user-study analysis script tests (night run T8).
#
# The study has NOT run. These tests exercise the analysis script only on
# the labelled synthetic TEST ONLY sheet in analysis/ (invented rows,
# never participant data) and on small in-memory cases with hand-checked
# statistics, so the script is ready and verified before Sohail runs the
# real study.

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = [pytest.mark.evaluation, pytest.mark.unit]

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "analysis" / "user_study_analysis.py"
SYNTHETIC = REPO / "analysis" / "synthetic_user_study_TEST_ONLY.csv"
KIT = REPO / "docs" / "05-quality" / "user-study-kit"


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("user_study_analysis", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


analysis = _load_script()


def test_synthetic_sheet_is_labelled_and_banner_is_printed() -> None:
    """Synthetic rows must never read as study results."""
    assert "synthetic" in SYNTHETIC.name.lower()
    report = analysis.analyse(SYNTHETIC)
    assert report.count("TEST ONLY - SYNTHETIC DATA") == 2
    assert "NOT study results" in report
    # Hand-counted from the synthetic sheet: system 32/36, comparison 23/36.
    assert "32/36 (88.9% of attempted tasks)" in report
    assert "23/36 (63.9% of attempted tasks)" in report
    # Median system task time: (300 + 330) / 2; median gain 2.5.
    assert "Median task time (tasks 1-3, on the assigned tool): 315.0 s" in report
    assert "median 2.5, mean 2.50 (n=6 paired)" in report
    assert "q1: median 4.5" in report
    assert "Mann-Whitney U=36, p=0.002 (exact)" in report
    assert "Fisher exact p=0.025" in report


def test_no_banner_for_a_real_named_sheet(tmp_path: Path) -> None:
    sheet = tmp_path / "results.csv"
    sheet.write_text(SYNTHETIC.read_text(encoding="utf-8"), encoding="utf-8")
    assert "TEST ONLY" not in analysis.analyse(sheet)


def test_mann_whitney_and_fisher_hand_checked() -> None:
    # Every A value above every B value: U = 3*3 = 9, exact two-sided
    # p = 2 / C(6,3) = 0.1.
    u_stat, p_value, method = analysis.mann_whitney_u([4.0, 5.0, 6.0], [1.0, 2.0, 3.0])
    assert (u_stat, method) == (9.0, "exact")
    assert p_value == pytest.approx(0.1)
    # Fisher [[3,0],[0,3]] two-sided p = 2 / C(6,3) = 0.1.
    assert analysis.fisher_exact_2x2(3, 0, 0, 3) == pytest.approx(0.1)
    # Wilcoxon, all six gains positive: W+ = 21, p = 2 / 2^6 = 0.03125.
    n_pairs, w_plus, p_wilcoxon = analysis.wilcoxon_signed_rank([2.0, 3.0, 1.0, 4.0, 2.0, 3.0])
    assert (n_pairs, w_plus) == (6, 21.0)
    assert p_wilcoxon == pytest.approx(0.03125)


def test_invalid_rows_are_refused_not_guessed(tmp_path: Path) -> None:
    header = "participant_code,group,task1_without_help,pre_score,q1\n"
    cases = [
        "P01,system,1,5,6\n",  # Likert above 5
        "P01,system,maybe,5,4\n",  # task token not 1/0/yes/no
        "P01,other,1,5,4\n",  # unknown group
        "P01,system,1,11,4\n",  # pre-test above 10
        "P01,system,1,5,4\nP01,system,1,5,4\n",  # duplicate code
    ]
    for index, body in enumerate(cases):
        sheet = tmp_path / f"bad{index}.csv"
        sheet.write_text(header + body, encoding="utf-8")
        with pytest.raises(analysis.StudyDataError):
            analysis.analyse(sheet)


def test_missing_cells_stay_out_of_denominators(tmp_path: Path) -> None:
    sheet = tmp_path / "partial.csv"
    sheet.write_text(
        "participant_code,group,task1_without_help,task2_without_help,"
        "system_seconds,pre_score,post_score,q1\n"
        "P01,system,1,,120,4,6,5\n"
        "P02,system,0,,180,,,\n",
        encoding="utf-8",
    )
    report = analysis.analyse(sheet)
    assert "1/2 (50.0% of attempted tasks)" in report
    assert "Task 2 (task2_without_help): not attempted/recorded" in report
    assert "median 2.0, mean 2.00 (n=1 paired)" in report
    assert "No comparison group was recorded" in report


def test_kit_files_exist_and_never_claim_the_study_ran() -> None:
    expected = [
        "README.md",
        "01-consent.md",
        "02-task-sheet.md",
        "03-pre-test.md",
        "04-post-test.md",
        "05-answer-key.md",
        "06-questionnaire.md",
        "07-google-form-layout.md",
        "08-comparison-group-protocol.md",
        "09-thesis-notes.md",
        "timing-sheet.csv",
    ]
    for name in expected:
        assert (KIT / name).exists(), f"user-study kit is missing {name}"
    readme = (KIT / "README.md").read_text(encoding="utf-8")
    assert "no study has run" in readme.lower()
    # The timing sheet ships as a header only: no invented participant rows.
    timing_lines = [
        line
        for line in (KIT / "timing-sheet.csv").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(timing_lines) == 1
    assert timing_lines[0].startswith("participant_code,group,company_ticker,")
    # Participant-facing tests carry no answer key.
    for name in ("03-pre-test.md", "04-post-test.md"):
        assert "answer key" not in (KIT / name).read_text(encoding="utf-8").lower()
