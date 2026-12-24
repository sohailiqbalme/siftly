# Financial Metric Catalogue (26 metrics)

Registry: `config/metrics.yaml` v1.1.0. Full definitions, inputs, worked
(illustrative) examples and RM-06 conventions: `docs/04-specs/formulas.md`
(FR-21 catalogue; SRS §3.9 mirror — SRS Word wins conflicts). Common rules
for every metric: Decimal arithmetic; decimal-fraction output for
margins/growth/yield, x-multiple for ratios, currency for MET-014/015,
0–9 integer for MET-024; missing input ⇒ `insufficient_data` with reason;
non-positive denominator (where listed) ⇒ `insufficient_data`; loss
numerators compute; averages need immediately consecutive prior period;
quarterly = standalone-quarter rate, never annualised; evidence records
inputs, source tags, period/duration and formula version.

| ID | Metric | Formula | Period | Sector |
|---|---|---|---|---|
| MET-001 | Revenue growth | (Rev−Rev_prior)/Rev_prior, prior revenue >0 | Annual YoY / quarterly QoQ | All |
| MET-002 | Net income growth | (NI−NI_prior)/NI_prior, prior NI >0 | Annual/quarterly | All |
| MET-003 | Gross margin | Gross profit (reported only)/Revenue | Annual/quarterly | All; no GP line ⇒ insufficient |
| MET-004 | Operating margin | Operating income (EBIT)/Revenue | Annual/quarterly | All |
| MET-005 | Net margin | Net income/Revenue | Annual/quarterly | All |
| MET-006 | ROE | NI/Average equity (avg >0) | Annual/quarterly | All; negative-equity distortion flagged via RULE-003 leg |
| MET-007 | ROA | NI/Average total assets | Annual/quarterly | All |
| MET-008 | ROIC | EBIT(1−tax rate)/(Equity+interest-bearing debt, ending); tax rate ∈[0,1], pre-tax >0 | Annual/quarterly | All |
| MET-009 | Current ratio | Current assets/Current liabilities | Point-in-time | All (interpretation sector-dependent) |
| MET-010 | Quick ratio | (Current assets−Inventory)/Current liabilities | Point-in-time | All |
| MET-011 | Debt-to-equity | Interest-bearing debt (ST+LT)/Equity, equity >0 | Point-in-time | All; non-positive equity ⇒ insufficient + RULE-003 leg |
| MET-012 | Debt-to-assets | Interest-bearing debt/Total assets | Point-in-time | All |
| MET-013 | Interest coverage | EBIT/Interest expense, interest >0 | Annual/quarterly | All; zero interest ⇒ insufficient (not infinite) |
| MET-014 | Operating cash flow | As reported (not calculated) | Annual/standalone quarter (derived only per duration rule) | All |
| MET-015 | Free cash flow | OCF − Capex (same duration) | Annual/quarterly | All |
| MET-016 | FCF margin | FCF/Revenue (same duration) | Annual/quarterly | All |
| MET-017 | Asset turnover | Revenue/Average total assets | Annual/quarterly | All |
| MET-018 | Inventory turnover | COGS (same-line tags disclosed)/Average inventory | Annual/quarterly | All; no inventory ⇒ insufficient |
| MET-019 | Receivables turnover | Revenue/Average trade receivables | Annual/quarterly | All |
| MET-020 | P/E | Price/EPS, EPS = NI/shares >0 | Annual EPS + dated price | All; needs authorized price |
| MET-021 | P/B | Price/(Equity/shares), book/share >0 | Point-in-time + price | All; needs price |
| MET-022 | EV/EBITDA | (Market cap+Debt−Cash)/(EBIT+reported D&A), EBITDA >0 | Annual + price | All; Depreciation alone ≠ D&A |
| MET-023 | Dividend yield | DPS (declared; fallback cash dividends paid/shares, tag disclosed)/Price | Annual + price | All; needs price |
| MET-024 | Piotroski F-Score | Sum of 9 original signals (see methodology) | Annual only, prior period required | All; incomplete signals ⇒ insufficient |
| MET-025 | Altman Z-Score | 1.2X1+1.4X2+3.3X3+0.6X4+1.0X5 (see methodology) | Annual only + price | **Excludes Financials**; Unknown ⇒ insufficient |
| MET-026 | Sloan accrual ratio | (NI−OCF)/Average total assets | Annual/quarterly, matched durations | All |

References: standard ratios — Graham and Dodd (1934) / SEC beginners'
guide as cited in formulas.md [25]/[3]; MET-024 Piotroski (2000) [5];
MET-025 Altman (1968) [24]; MET-026 Sloan (1996) [4]. No new metric is
introduced by this catalogue; future metrics require spec + golden tests +
formula-version bump (FR-21.6).
