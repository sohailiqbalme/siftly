# Financial Methodology

Methodology of record: `docs/04-specs/formulas.md` (formula version 1.1.0,
`config/metrics.yaml`), `docs/04-specs/risk-rules.md`, decisions in
`../decisions/FINANCIAL_DECISIONS_V1.md` and `D102_FILING_OBSERVATIONS.md`.
This document consolidates; it does not override the specs.

## Principles

1. **Deterministic, evidence-backed:** every displayed number comes from
   deterministic code with an Evidence record (inputs, tags, formula
   version, period/duration, source). The LLM explains; it never calculates.
2. **Reported lines only (D9(b)):** no derived line items (gross profit is
   never revenue−cost); alternate XBRL tag only for the same reported line,
   exact unit/period, tag disclosed.
3. **Fail closed:** missing/inapplicable ⇒ `insufficient_data` /
   `not_applicable` with a reason, never a guess, zero-fill or clamp.
4. **No advice:** findings are educational flags/observations with evidence;
   no buy/sell/hold, prediction, ranking or composite score.

## Period normalization

- Duration explicit per line item: annual, standalone quarterly, cumulative
  (year-to-date), point-in-time, unknown (legacy, never assumed).
- Standalone quarter derived only as cumulative minus compatible cumulative
  predecessor (Q2 = H1−Q1, Q3 = 9M−H1; Q4 = Annual−9M by the same rule)
  with same company/currency/provider/source concept/fiscal-year start;
  derivation named in Evidence. Balance-sheet items, DPS and tax rate are
  never subtracted. Without a compatible predecessor the flow is withheld.
- Quarterly figures are quarter rates: never annualised, never trended
  against annual/cumulative figures; income and cash-flow durations must
  match before combining (legacy ambiguous quarterly cash flows withheld).
- Gaps never bridged: growth/averages/Piotroski/trends need immediately
  consecutive periods (annual 300–430 days, quarterly 60–120); annual growth
  is year-on-year, quarterly is quarter-on-quarter.
- Restatements/amendments: versioned statement rows with supersession and
  cutoff selection; no future-information leakage; snapshots retain the
  evidence/version they were computed with.
- Currency/unit: exact filing unit only; scale/unit errors flagged by
  validation (FR-3); no invented FX conversion in peer comparison.

## Calculation conventions

- Averages = (current + immediately prior)/2 for average-balance metrics.
- Positive-denominator rule, unclamped tax rate, loss numerators compute,
  negative magnitude items rejected (see Financial Decisions v1).
- **Precision:** Decimal arithmetic end-to-end; money/ratios stored at
  fixed-point precision (Numeric(38,12) metric/peer, Numeric(28,8) OHLC per
  RM-04, deterministic ROUND_HALF_UP quantization — SQLite-verified,
  PostgreSQL 18 execution pending); display rounding (percentages, x
  multiples) is presentation-only and never feeds comparisons; threshold
  boundary equality passes (RULE-005 exact-N fires by definition).
- Margins/growth/yield are decimal fractions internally (0.02 = 2%).

## Models

- **Piotroski F-Score (MET-024):** 9 original signals (ROA>0; OCF>0; ROA
  rising; OCF>NI; leverage = LTD/average assets falling; current ratio
  rising; no new shares, split-restated when split data exists; gross
  margin rising; asset turnover rising). Annual-only; any unavailable
  signal ⇒ `insufficient_data` (never 0, never a comparable partial score).
  Adaptation: reported gross profit required (D9(b)); split limitation
  documented.
- **Altman Z-Score (MET-025):** original public-manufacturing coefficients
  Z = 1.2X1+1.4X2+3.3X3+0.6X4+1.0X5, zones 1.81/2.99 as documented;
  annual-only; Financials `not_applicable`, Unknown sector
  `insufficient_data`. Adaptations: total liabilities = assets−equity
  (equity tag may include NCI, disclosed); market equity from authorized
  price × shares. No private/non-manufacturing/emerging-market variant is
  implemented; distress wording is probabilistic, never a guarantee.
- **Sloan accrual ratio (MET-026):** (NI−OCF)/average total assets;
  earnings-quality signal only.

## Risk and peers

8 rules (liquidity, profitability, leverage, FCF, margin pressure, two
divergence rules, data quality) with distinct states — triggered / not
triggered / insufficient data / not applicable / not configured / evaluation
error; insufficient evidence is never safety; data-quality risk is never
merged into a financial-risk score. Thresholds: D103 project-defined values
(activation pending). OBS-001: neutral dated filing events, 365-day window.
Peers: ≥3 eligible, median/range only, eligibility by
sector/currency/unit/duration/period/formula version/quote date.
