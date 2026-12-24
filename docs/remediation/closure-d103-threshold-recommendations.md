# D103 — Risk-threshold recommendations for supervisor review

**Date:** 2026-12-24 · **Slice:** RM-02–RM-07 closure, slice B ·
**Status: recommendations only at time of writing; superseded 2026-12-24 — the recommended values were activated as project-defined screening parameters (see `docs/decisions/D103_RISK_THRESHOLDS.md`).**
`config/risk_rules.yaml` was verified in this slice: all seven thresholds
remain `value: null`, `threshold_version: "0.1.0-provisional"`, every rule
`status: provisional_tbd` (RULE-006/007/008 are threshold-free). A regression
test (`test_shipped_thresholds_are_all_null`) now pins that state so a value
cannot slip in unreviewed.

**Supervisor decision needed (D103):** set, adjust, or confirm leaving unset
each value below, and confirm the `threshold_version` bump that must
accompany any change. Until then every threshold-dependent leg reports
`not_configured` and never fires; the threshold-free legs (negative net
income, negative FCF, non-positive equity, RULE-006/007/008) still judge.

## How the recommendations were chosen

These rules are **risk flags**, not "healthy company" grades, so each
recommended value is an early-warning floor/maximum rather than a textbook
healthy average — a floor set at the healthy average would flag roughly half
of all sound companies. Each row gives the recommended value, the stricter
textbook alternative if the supervisor prefers flagging "below healthy", the
evidence, sector caveats, and the exact boundary behaviour in code.

Boundary behaviour for every threshold leg (verified by tests in
`backend/tests/unit/test_financial_closure.py` and the existing rule suites):
**equality never fires** — a figure exactly at its limit passes (`<` / `>`
comparisons only); one step past the limit fires. The exception is
RULE-005's count: exactly N consecutive falls **does** fire (that is the
rule's definition), and a flat margin is not a fall. Missing metrics are
`insufficient_data`, never treated as favourable; a null threshold leg is
reported not evaluated and a clean "did not fire" is never claimed while a
leg is unjudged.

## Recommendations

| Rule | Threshold | Recommended | Stricter alternative | Unit |
|---|---|---|---|---|
| RULE-001 | `min_current_ratio` | **1.2** | 1.5 (textbook healthy floor) | x |
| RULE-001 | `min_quick_ratio` | **0.8** | 1.0 (acid-test line) | x |
| RULE-002 | `min_net_margin` | **0.02** | 0.05 ("thin" band) or 0.0 (loss only) | ratio |
| RULE-003 | `max_debt_to_equity` | **2.0** | 1.5 | x |
| RULE-003 | `min_interest_coverage` | **2.0** | 3.0 (lender comfort) | x |
| RULE-004 | `min_fcf_margin` | **0.02** | 0.05 ("low" band) or 0.0 (negative only) | ratio |
| RULE-005 | `consecutive_declining_periods` | **2** | 3 (fewer false alarms, slower) | periods |

### RULE-001 — Liquidity (`min_current_ratio` 1.2, `min_quick_ratio` 0.8)

- Evidence: a current ratio of 1.5–2.0 and quick ratio ≥ 1.0 are the usual
  "healthy" benchmarks; below 1.0 current liabilities exceed current assets
  outright, and 1.0–1.5 is "tight but manageable". Lender minimums commonly
  sit at current ≥ 1.25 and quick ≥ 1.0, with 1.2 / 0.8 used as
  small-business non-negotiable floors. Recommending 1.2 / 0.8 flags
  genuinely thin liquidity without flagging every retailer.
- Sector caveats: retail/grocery and fast-turnover businesses run soundly at
  current ratios near 1.0 and quick ratios far below 0.8 (inventory converts
  in days; a large grocer example runs ~0.2 quick). Software firms carry
  deferred revenue in current liabilities, depressing both ratios without
  cash risk. Financials: current/quick ratios are not meaningful for banks —
  consider excluding Financials via `applicable_sectors` if values are set.
- Boundary: ratio exactly 1.2 / 0.8 passes; 1.1999 fires (tested).

### RULE-002 — Profitability (`min_net_margin` 0.02)

- Evidence: Damodaran's January 2026 US data (5,994 firms) puts the aggregate
  net margin at 9.74% (8.56% ex-financials), but industry aggregates run from
  ~1.3% (grocery retail, autos) and 3.9% (apparel) to 25.5% (software);
  a common rule of thumb calls < 5% thin, 10% healthy. A 0.02 floor flags
  only near-zero profitability. Note 0.0 would add nothing: RULE-002 already
  fires threshold-free on negative net income, and with positive revenue a
  negative margin is the same event.
- Sector caveats: grocery, autos, airlines and other structurally thin
  sectors live near or below 2% in normal years and would flag often;
  one-off charges (impairments, tax items) can push a sound year under 2%.
  If that noise is unacceptable, the honest options are 0.0 (loss-only,
  redundant) or sector-specific values later — the config currently holds
  one value per threshold, with sector applicability per rule only.
- Boundary: margin exactly 0.02 passes; below fires. Negative income fires
  regardless of this threshold.

### RULE-003 — Leverage (`max_debt_to_equity` 2.0, `min_interest_coverage` 2.0)

- Definitions in this system: debt-to-equity is **interest-bearing debt**
  (long-term + short-term debt) / shareholders' equity (MET-011) — narrower
  than total-liabilities/equity benchmarks, so 2.0 here is more lenient than
  the same number in total-liabilities terms. Interest coverage is operating
  income (EBIT) / interest expense (MET-013).
- Evidence: for non-financials, D/E below 1.0 is conservative, 1.0–2.0
  moderate, above 2.0 stretched/highly leveraged. Interest coverage above
  3x is comfortable, 1.5–3x caution, below 1.5x distress; lenders typically
  look for 2–3x. Recommending D/E max 2.0 and coverage min 2.0 flags the
  stretched zone without flagging normal industrial leverage.
- Sector caveats: utilities, real estate/REITs and telecoms routinely carry
  D/E of 1.5–3+ against stable regulated/contracted cash flows; banks'
  leverage is the business model (use capital-adequacy measures instead) —
  strongly consider excluding Financials from RULE-003 via
  `applicable_sectors`. Asset-light technology firms rarely exceed 0.5, so
  2.0 will almost never flag them; that is a deliberate false-negative
  trade-off of a single universal value. Negative/zero equity already fires
  threshold-free (D/E is not meaningful there), including buyback-driven
  negative equity at mature firms — the finding wording says leverage
  "cannot be judged safe from the ratio", not that the firm is insolvent.
- Boundary: D/E exactly 2.0 and coverage exactly 2.0 pass; D/E above or
  coverage below fires. Equity exactly 0 fires (threshold-free leg).

### RULE-004 — Free cash flow (`min_fcf_margin` 0.02)

- Evidence: FCF margin is strongly sector-dependent — software/asset-light
  firms run 15–30%+, industrials/energy mid-single digits, retail ~1–6%,
  utilities can be structurally negative during investment programmes.
  Cross-sector bands commonly used: < 5% low, 5–12% average, 12–20% strong.
  A 0.02 floor flags near-zero cash conversion; 0.0 would be redundant
  (RULE-004 already fires threshold-free on negative FCF, same sign event).
- Sector caveats: utilities and growth-phase firms investing heavily will
  flag at 0.02 in normal investment years; banks'/financials' FCF margin is
  not a meaningful construct — consider excluding Financials. A single
  quarter's FCF margin is seasonal (working-capital swings); the flag is
  more meaningful on annual periods.
- Boundary: margin exactly 0.02 passes; below fires. Negative FCF fires
  regardless.

### RULE-005 — Margin pressure (`consecutive_declining_periods` 2)

- Rationale: 2 consecutive falls (3 computed values) is the smallest run
  that distinguishes a trend from one soft period; it is also what the
  existing tests and threshold-distance code exercise. 3 falls needs 4
  values and delays the flag by a full period — on annual data that means
  waiting three years of decline before flagging.
- Caveats: on quarterly data, 2 falls can be ordinary seasonality (the rule
  compares consecutive quarters, not year-on-year); on annual data it is a
  two-year erosion. Gaps and uncomputed periods break the run (never
  bridged), so sparse filers may never accumulate a run. If the supervisor
  wants one value for both period types, 2 is the balanced choice; a
  period-type-specific count would be a future config change, not a value
  change.
- Boundary: exactly 2 falls fires; 1 fall does not; a flat margin breaks
  the run (not a fall). Fewer than N+1 computed values is
  `insufficient_data`, not a pass.

## What activation would require (not done here)

1. Supervisor confirms values (or the stricter alternatives, or leaving any
   threshold null — mixed states are supported per leg).
2. Edit `config/risk_rules.yaml` values + `source` labels, bump
   `threshold_version` (e.g. `0.2.0`), and decide Financials applicability
   for RULE-001/003/004.
3. Re-run risk suites + benchmark; findings then record the new version.
   Existing snapshots keep the version they were judged against.

## Sources

Benchmark ranges above are summarised from: Damodaran (NYU Stern) "Margins
by Sector (US)", January 2026 data as reported in industry summaries;
standard liquidity/leverage/coverage benchmark references (current 1.5–2.0
healthy, quick ≥ 1.0, D/E > 2.0 stretched for non-financials, coverage
> 3x comfortable / < 1.5x distress, lender floors near current 1.25 /
quick 1.0); and FCF-margin sector-band summaries (software 15–30%+,
retail 1–6%, < 5% low cross-sector). These are rules of thumb for an
educational flagging system, not credit standards; the supervisor's values,
once set, are the system's source of truth and should cite this document or
their own rationale in the config `source` field.
