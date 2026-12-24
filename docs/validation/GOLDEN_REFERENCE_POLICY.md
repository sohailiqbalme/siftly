# Golden Reference Policy

Golden fixtures (`backend/tests/golden/`, 10 companies: AAPL, AMZN, BAC,
CAT, GE, GOOGL, JNJ, JPM, MSFT, NVDA) hold independently calculated expected
financial results. They are do-not-touch files (AGENTS.md): changes require
owner acceptance with a justification pack; supervisor approval is not
required for routine golden verification (category A/D, not E).

1. **Independence:** expected values come from
   `backend/tests/golden/m3_golden_calc.py`, which shares no production
   formula code. Production code never generates its own expected values.
2. **Inputs frozen:** fixture inputs/prices change only with source-filing
   evidence (accession recorded); convention changes alter expected
   status/values, never inputs silently.
3. **Never fit to pass:** an expected value is changed only when independent
   recalculation shows the old value embodied a wrong convention, wrong
   source data, period-normalization or precision error — classified per
   change (methodology correction / source error / normalization /
   precision / expected-value defect / production defect / calculator
   defect / unjustified / unresolved).
4. **Full disclosure per change:** company, period, source statement,
   inputs, old/new expected, difference, old/new formula, calculation
   steps, reference, root cause, regression implication
   (`GOLDEN_CHANGE_JUSTIFICATION.md`).
5. **History preserved:** prior expected values remain visible in the
   justification record and git history; snapshots computed under older
   formula versions are not rewritten.
6. **Tolerance:** stored expected values carry full Decimal precision;
   comparison tolerance is the golden suite's documented tolerance — a
   change beyond tolerance is a change, not rounding noise.
7. **Coverage honesty:** fixtures exercise the metrics their reported lines
   support; price-dependent and gross-profit-dependent metrics may be
   `insufficient_data` by design — that state is itself an expected result.
