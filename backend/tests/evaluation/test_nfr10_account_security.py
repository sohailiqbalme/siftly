# m10_evaluation — NFR-10 account security measurement (R-10).
#
# The fixed set is the existing M11 suite (23 cases, TC-SEC-01–23) —
# this test proves the set is complete (at least 20 cases, every
# required category covered, every case mapped to a covering test that
# exists) and reports it. The cases themselves run in the full suite
# (`backend/tests/security/test_m11_security_nfr10.py`, 5 test
# functions); the evaluation report records their pass count from that
# run. Nothing is duplicated here, and no case is invented.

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


def test_nfr10_case_set_is_complete_and_mapped_to_covering_tests() -> None:
    """NFR-10: the fixed set has >=20 cases, covers every category, and maps to tests."""
    assert len(CASES) >= MIN_CASES, f"only {len(CASES)} cases, need {MIN_CASES}"
    case_ids = [case.case_id for case in CASES]
    assert len(set(case_ids)) == len(case_ids), "duplicate case ids"
    test_source = NFR10_TEST_FILE.read_text(encoding="utf-8")
    for case in CASES:
        assert f"def {case.covering_test}" in test_source, (
            f"{case.case_id} maps to {case.covering_test}, which does not exist"
        )
    for category in REQUIRED_CATEGORIES:
        assert any(category in case.requirement for case in CASES), (
            f"required category not covered: {category}"
        )
    assert SCRIPTING_CASE in test_source, "scripting case TC-SEC-22b not in the NFR-10 suite"
    print(
        f"\nEVAL-RESULT nfr10 cases={len(CASES)} (+{SCRIPTING_CASE} scripting) "
        f"covering_test_functions={len({case.covering_test for case in CASES})} "
        f"categories={len(REQUIRED_CATEGORIES)}/{len(REQUIRED_CATEGORIES)}"
    )
