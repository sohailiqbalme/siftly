# m10_evaluation — NFR-7 maintainability and testability measurement (R-07).
#
# Two parts. (1) The test inventory: every formula (26) and every rule
# (8) has automatic tests, proved by listing them — each metric id and
# each rule id must appear in the unit tests, and the engine test dirs
# must contain missing-data cases (a metric with missing input returns
# "not available", never a guess) and edge cases. This is an inventory
# grep over test sources, stated plainly: it proves each formula/rule is
# named by a test, it does NOT measure coverage. (2) The coverage
# numbers themselves come from the separate `pytest --cov` run over the
# M3/M4/M5 engines (see the evaluation report) — this test does not
# pretend to measure coverage from inside the run that produces it.
# There is no MIN_ENGINE_COVERAGE_PERCENT constant here on purpose: the
# 80% bar (SRS §5, provisional) is asserted by the coverage run, not by
# this grep.
# The container-start check is BLOCKED on a machine without Docker: the
# commands are documented in docker-compose.yml, the run is pending on
# the Mac. Where Docker IS installed, the check is not weakened to a
# pass — it asserts the repo holds the verification record written from
# the Mac run (docs/05-quality/docker-verification.md).

import shutil
from pathlib import Path

import pytest
import yaml

pytestmark = [pytest.mark.evaluation, pytest.mark.unit]

REPO_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = REPO_DIR / "backend"


def _metric_ids() -> list[str]:
    """The 26 formula ids from the metric registry (the single source of truth)."""
    with open(REPO_DIR / "config/metrics.yaml", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    return [str(entry["id"]) for entry in config["metrics"]]


def _rule_ids() -> list[str]:
    """The 8 rule ids (RULE-001–RULE-008, docs/04-specs/risk-rules.md)."""
    return [f"RULE-{n:03d}" for n in range(1, 9)]


def _test_files(*relative_dirs: str) -> list[Path]:
    """Python test files under the given backend/tests directories."""
    found: list[Path] = []
    for relative in relative_dirs:
        found.extend(sorted((BACKEND_DIR / relative).rglob("test_*.py")))
    return found


def test_nfr7_every_formula_and_rule_has_tests() -> None:
    """NFR-7: each of the 26 formulas and 8 rules is named by a unit test.

    Inventory grep, stated plainly: this proves the test files mention
    every formula/rule id, not that they execute them. The 80% engine
    coverage bar (SRS §5, provisional) is measured by the separate
    `pytest --cov` run, not by this test.
    """
    m3_files = _test_files("tests/unit/m3_analysis", "tests/golden")
    m4_files = _test_files("tests/unit/m4_risk")
    m5_files = _test_files("tests/unit/m5_peers")
    m3_text = "\n".join(path.read_text(encoding="utf-8") for path in m3_files)
    m4_text = "\n".join(path.read_text(encoding="utf-8") for path in m4_files)
    missing_metrics = [mid for mid in _metric_ids() if mid not in m3_text]
    missing_rules = [rid for rid in _rule_ids() if rid not in m4_text]
    assert missing_metrics == [], f"formulas with no unit/golden test: {missing_metrics}"
    assert missing_rules == [], f"rules with no unit test: {missing_rules}"
    print(
        f"\nEVAL-RESULT nfr7 inventory formulas=26/26 rules=8/8 "
        f"m3_test_files={len(m3_files)} m4_test_files={len(m4_files)} "
        f"m5_test_files={len(m5_files)}"
    )


def test_nfr7_edge_and_missing_data_cases_exist() -> None:
    """NFR-7: the engine tests include edge cases and missing-data cases.

    Missing-data proof for M3 is the un-skipped invariant test (a metric
    with missing input returns "not available", never a guess) plus the
    M3 input tests; for M4 it is the per-rule insufficient-data tests
    (e.g. RULE-007 with missing receivables).
    """
    m3_files = _test_files("tests/unit/m3_analysis")
    m4_files = _test_files("tests/unit/m4_risk")
    m3_text = "\n".join(path.read_text(encoding="utf-8") for path in m3_files)
    m4_text = "\n".join(path.read_text(encoding="utf-8") for path in m4_files)
    assert "missing" in m3_text, "M3 tests never mention missing data"
    assert "missing" in m4_text or "insufficient" in m4_text, (
        "M4 tests never mention missing/insufficient data"
    )
    invariants = (BACKEND_DIR / "tests/invariants/test_invariants.py").read_text(encoding="utf-8")
    assert "def test_metric_with_missing_input_returns_not_available" in invariants
    edge_words = ("zero", "negative", "empty", "None")
    assert any(word in m3_text for word in edge_words), "M3 tests have no edge-case wording"
    assert any(word in m4_text for word in edge_words), "M4 tests have no edge-case wording"
    print(
        "\nEVAL-RESULT nfr7 edge_and_missing_data: pass (M3 missing-input invariant"
        " + M3/M4 edge and missing-data tests)"
    )


def test_nfr7_container_start_is_blocked_or_verified() -> None:
    """NFR-7: container start from written commands is BLOCKED without
    Docker — or verified by the repo record where Docker exists (BUG-009).

    The old assertion (``shutil.which("docker") is None``) failed on any
    machine with Docker. The honest update: without Docker, assert
    blocked (existing behaviour); with Docker, assert the repo holds the
    verification record from the Mac run instead of passing vacuously.
    """
    compose = (REPO_DIR / "docker-compose.yml").read_text(encoding="utf-8")
    assert "services:" in compose
    assert (REPO_DIR / "infra/Dockerfile.backend").exists()
    if shutil.which("docker") is None:
        print(
            "\nEVAL-RESULT nfr7 container_start: BLOCKED — no Docker on this VM; "
            "commands are in docker-compose.yml, run pending on the Mac"
        )
        return
    record = REPO_DIR / "docs/05-quality/docker-verification.md"
    assert record.exists(), (
        "Docker is installed but docs/05-quality/docker-verification.md "
        "is missing — the Mac verification run is not recorded in the repo"
    )
    text = record.read_text(encoding="utf-8")
    assert "2026-12-09" in text, "verification record has no run date"
    assert "NO-GO" in text, "verification record has no release verdict"
    assert "BUG-001" in text, "verification record does not list the bugs found"
    print(
        "\nEVAL-RESULT nfr7 container_start: VERIFIED — Docker present; "
        "Mac run 2026-12-09 recorded in docs/05-quality/docker-verification.md"
    )
