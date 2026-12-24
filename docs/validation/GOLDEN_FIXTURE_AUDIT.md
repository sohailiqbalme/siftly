# Golden Fixture Audit

Source: `../remediation/closure-golden-owner-review.md` (2026-12-24),
reused, not redone. Baseline `2600d95` + uncommitted RM tree.

- **Fixtures:** 10 (AAPL, AMZN, BAC, CAT, GE, GOOGL, JNJ, JPM, MSFT, NVDA).
  Independent calculator `--check`: **10/10 CHECK OK**. Golden suite:
  12 passed (RM final report).
- **Inputs/prices:** byte-identical to HEAD in all three changed fixtures
  (programmatic comparison); only `expected` entries and the
  `expected_computed_by` note differ.
- **Changed entries:** 9 total — AMZN 3 status + 3 trend, MSFT 1 value
  (Piotroski 5→6), NVDA 1 status + 1 trend. No other expected entry in any
  fixture changed; no computed value that stayed computed changed.
- **Classification:** every change is a financial-methodology correction
  (RM-06 conventions: positive denominators, unclamped tax rate,
  prior-loss growth, Piotroski signal-5 original definition) or its
  trend consequence. No source-data error, production defect, calculator
  defect or unjustified change was found; each old value was arithmetically
  reproducible under the old convention.
- **Calculator verification:** scratch Decimal recalculation (no production
  imports) reproduced every new expected value to stored precision and
  every old value under the old convention — the calculator and the
  convention change are consistent.
- **Open:** owner acceptance of the three fixture changes before any commit
  (do-not-touch gate). If the owner directs reverting a convention,
  formulas.md, engine, calculator and fixtures must revert together.
