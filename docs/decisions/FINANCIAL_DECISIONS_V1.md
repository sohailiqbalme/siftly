# Financial Decisions v1

Internal financial decisions (category A), 2026-12-24. Evidence and full
rationale: `../remediation/closure-d103-threshold-recommendations.md`
(D103), `docs/04-specs/formulas.md` (formula v1.1.0),
`../remediation/closure-golden-owner-review.md` (golden).
**No config/code changed in this slice**: `config/risk_rules.yaml` still
holds null thresholds at `0.1.0-provisional`, pinned by
`test_shipped_thresholds_are_all_null`. Activation is queued in
`IMPLEMENTATION_CHANGE_PLAN.md` under owner approval.

## D103 — Risk thresholds: adopted project-defined screening parameters

These are early-warning screening floors/maxima for an educational flagging
system — **project-defined parameters, not regulatory requirements and not
universal financial standards**. No authoritative source supports a single
universal value for any of them; sector caveats are part of the decision.

| Rule | Parameter | Adopted value | Unit | Operator / boundary | Status |
|---|---|---|---|---|---|
| RULE-001 | min_current_ratio | 1.2 | x | fires iff ratio < 1.2; equality passes | Project-defined, sector-restricted |
| RULE-001 | min_quick_ratio | 0.8 | x | fires iff < 0.8; equality passes | Project-defined, sector-restricted |
| RULE-002 | min_net_margin | 0.02 | ratio (2%, decimal fraction) | fires iff < 0.02; equality passes | Project-defined |
| RULE-003 | max_debt_to_equity | 2.0 | x (interest-bearing debt/equity, MET-011) | fires iff > 2.0; equality passes | Project-defined, sector-restricted |
| RULE-003 | min_interest_coverage | 2.0 | x (EBIT/interest, MET-013) | fires iff < 2.0; equality passes | Project-defined, sector-restricted |
| RULE-004 | min_fcf_margin | 0.02 | ratio (2%, decimal fraction) | fires iff < 0.02; equality passes | Project-defined, sector-restricted |
| RULE-005 | consecutive_declining_periods | 2 | periods (falls; needs 3 computed values) | exactly 2 consecutive falls fires; flat breaks run | Project-defined |

Decisions bundled with the values:

- **Units:** margins are decimal fractions (0.02 = 2%), never percentage
  points, in config, findings and evidence. Ratios are multiples (x).
- **Sector restriction:** Financials are excluded from the *threshold legs*
  of RULE-001, RULE-003 and RULE-004 (current/quick ratios, industrial
  leverage/coverage and FCF margin are not meaningful for banks/financial
  institutions). Threshold-free legs (negative net income, negative FCF,
  non-positive equity) and RULE-002/005/006/007/008 still evaluate with
  sector-aware wording; exclusion yields `not_applicable` for that leg,
  never a silent pass. Implementing the exclusion is part of activation
  (current config has `applicable_sectors: ["*"]`).
- **Threshold-free legs unchanged:** negative net income (RULE-002),
  non-positive equity (RULE-003), negative FCF (RULE-004) fire regardless;
  0.0 margin floors were rejected as redundant with those legs.
- **Missing data** is `insufficient_data`, never favourable; an unconfigured
  leg is reported not evaluated and a clean "did not fire" is never claimed
  while a leg is unjudged.
- **False positives/negatives (accepted, documented):** thin-margin sectors
  (grocery, autos, airlines), retail/grocery liquidity, deferred-revenue
  software balance sheets, utilities/REIT/telecom leverage, growth-phase
  capex and quarterly seasonality (RULE-004/005) can flag sound companies;
  asset-light firms will rarely flag on D/E. Findings are flags for
  explanation, not distress verdicts.
- **Alternatives rejected:** textbook "healthy" floors (current 1.5, quick
  1.0, coverage 3.0, margins 0.05) would flag roughly half of sound
  companies; master-prompt initial hypotheses (1.0/0.7/0/2.0/1.5/0/3) were
  investigated, not adopted as-is. Sector-specific threshold tables are a
  future config change, not a value change.
- **Versioning:** activation bumps `threshold_version` (proposed `0.2.0`),
  sets per-threshold `source` to this document, and re-runs risk suites +
  benchmark. Existing snapshots keep the version they were judged against.

## Other financial decisions confirmed

- **Denominators fail closed:** equity, assets, revenue, current
  liabilities, interest expense, EPS, book value/share, EBITDA, enterprise
  value, invested capital and prior-period growth bases must be positive,
  else `insufficient_data`. Loss numerators still compute. Negative
  magnitude items (capex, debt, inventory) are rejected, never `abs()`-fixed.
- **Tax rate never clamped:** rate outside [0,1] or derived from
  non-positive pre-tax income ⇒ ROIC `insufficient_data`.
- **Durations explicit; gaps never bridged** (annual consecutive 300–430d,
  quarterly 60–120d); standalone quarter only by compatible cumulative
  subtraction; quarterly never annualised or trended against annual/cumulative.
- **Named models:** Piotroski/Altman annual-only; Piotroski signal 5 =
  long-term debt/average total assets falling (original); incomplete
  Piotroski signals ⇒ `insufficient_data`, never zero-filled or shown as a
  comparable complete score; Altman excluded for Financials, Unknown sector
  ⇒ `insufficient_data`; no manufactured coefficients, no bankruptcy claim.
- **Peers:** min 3 eligible peers, median/range only, per-peer
  currency/unit/duration/period/formula-version eligibility, no invented FX.
- **Precision:** Decimal arithmetic; display rounding separate from
  calculation; no premature rounding (see `../financial/FINANCIAL_METHODOLOGY.md`).
