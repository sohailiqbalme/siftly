# m10_evaluation — NFR-1 calculation accuracy measurement (R-01).
#
# The Step 5 golden tests ARE the measurement: 10 companies, every
# metric of every period against hand-calculated values from official
# 10-K filings, within the written rounding limit (ratios/multiples
# ±0.001, money MET-014/MET-015 ±0.01, Altman Z-Score ±0.01, Piotroski
# F-Score exact). This test runs that set through the harness and
# reports the pass count — it does not rebuild the golden tests, and it
# does not touch the golden expected files.

import pytest

from tests.golden.test_m3_golden import (
    _fixture_paths,
)
from tests.golden.test_m3_golden import (
    test_every_formula_has_at_least_one_computed_golden_case as _check_every_formula_covered,
)
from tests.golden.test_m3_golden import (
    test_golden_company_metrics_match_hand_calculated_values as _check_golden_company,
)

pytestmark = [pytest.mark.evaluation, pytest.mark.golden]

# The NFR-1 bar, written in the test (SRS §5, provisional): 100%.
NFR1_MIN_PASS_RATE = 1.0


def test_nfr1_golden_set_passes_within_the_written_rounding_limit() -> None:
    """NFR-1: 11/11 golden cases pass within the written rounding limit."""
    fixture_paths = _fixture_paths()
    assert len(fixture_paths) == 10, f"expected 10 golden companies, found {len(fixture_paths)}"
    passed = 0
    for fixture_path in fixture_paths:
        _check_golden_company(fixture_path)
        passed += 1
    _check_every_formula_covered()
    total_cases = len(fixture_paths) + 1
    passed_cases = passed + 1
    print(
        f"\nEVAL-RESULT nfr1 companies={len(fixture_paths)} "
        f"cases={passed_cases}/{total_cases} pass_rate={passed_cases / total_cases}"
    )
    assert passed_cases / total_cases >= NFR1_MIN_PASS_RATE
