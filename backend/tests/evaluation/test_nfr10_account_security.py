# m10_evaluation — NFR-10 account security measurement (R-10).
#
# The fixed set is the existing M11 suite (23 cases, TC-SEC-01–23) —
# this test proves the set is complete (at least 20 cases, every
# required category covered, every case mapped to a covering test that
# exists) and then RUNS the covering suite as a subprocess and requires
# it to pass (m-T15): a case counts only when its covering test actually
# passes, not when its name merely appears in the suite file. The cases
# themselves live in `backend/tests/security/test_m11_security_nfr10.py`
# (5 test functions); the evaluation report records their pass count
# from this run. Nothing is duplicated here, and no case is invented.

import subprocess
import sys
from pathlib import Path

import pytest

from tests.evaluation.nfr10_cases import CASES, SCRIPTING_CASE

pytestmark = [pytest.mark.evaluation, pytest.mark.unit]

BACKEND_DIR = Path(__file__).resolve().parents[2]
NFR10_TEST_FILE = BACKEND_DIR / "tests/security/test_m11_security_nfr10.py"

# The NFR-10 bars, written in the test (SRS §5, provisional).
MIN_CASES = 20
REQUIRED_CATEGORIES = (
    "valid login",
    "invalid login",
    "wrong password",
    "expired token",
    "non-admin access",
    "rate limit",
    "lockout",
    "reset link expiry",
    "injection",
)


def test_nfr10_case_set_is_complete_and_covering_tests_pass() -> None:
    """NFR-10: the fixed set has >=20 cases, covers every category, and its covering tests pass."""
    assert len(CASES) >= MIN_CASES, f"only {len(CASES)} cases, need {MIN_CASES}"
    case_ids = [case.case_id for case in CASES]
    assert len(set(case_ids)) == len(case_ids), "duplicate case ids"
    for category in REQUIRED_CATEGORIES:
        assert any(category in case.requirement for case in CASES), (
            f"required category not covered: {category}"
        )

    # Every case maps to a real covering test function in the suite module.
    import tests.security.test_m11_security_nfr10 as sec_suite

    covering = sorted({case.covering_test for case in CASES})
    for test_name in covering:
        assert callable(getattr(sec_suite, test_name, None)), (
            f"{test_name} does not exist in the NFR-10 suite"
        )

    # m-T15: run the covering tests instead of grepping for their names.
    # The suite passes only when every covering test passes; a failure
    # here fails this measurement with the suite's own output attached.
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            str(NFR10_TEST_FILE),
        ],
        cwd=str(BACKEND_DIR),
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert result.returncode == 0, (
        "the NFR-10 covering suite failed:\n" + result.stdout[-3000:] + result.stderr[-1000:]
    )
    # The scripting sub-case (TC-SEC-22b) has no test function of its own;
    # it is asserted inside the injection test, which just ran and passed.
    assert SCRIPTING_CASE in NFR10_TEST_FILE.read_text(encoding="utf-8"), (
        "scripting case TC-SEC-22b not in the NFR-10 suite"
    )
    print(
        f"\nEVAL-RESULT nfr10 cases={len(CASES)} (+{SCRIPTING_CASE} scripting) "
        f"covering_test_functions={len(covering)} ran_and_passed={len(covering)} "
        f"categories={len(REQUIRED_CATEGORIES)}/{len(REQUIRED_CATEGORIES)}"
    )
