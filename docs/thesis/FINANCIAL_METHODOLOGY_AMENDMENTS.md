# Financial Methodology Amendments — Ready-to-Insert Thesis Text

Insert into the thesis methodology chapter (financial analysis subsection)
with the metric table in the appendix catalogue; verify exact heading
numbers in the .docx at insertion. Threshold values are the adopted
project-defined parameters from `../decisions/FINANCIAL_DECISIONS_V1.md`
(placeholder state: decided internally, config activation pending — update
that one sentence when activation lands). Citations use existing thesis
reference numbers where known from `docs/04-specs/formulas.md`
([3] SEC guide, [4] Sloan 1996, [5] Piotroski 2000, [24] Altman 1968,
[25] Graham and Dodd 1934); renumber to the thesis list at insertion.

---

### Financial statement normalization

The system stores each financial line exactly as reported in the filing.
No line item is derived from other lines: gross profit, for example, is
used only when the filing reports it, and is never reconstructed as revenue
minus cost of sales. An alternate taxonomy tag is accepted only for the
same reported line, in the exact unit and period of the filing, and the tag
used is recorded in the evidence for every calculated figure. Each line
carries an explicit duration — annual, standalone quarter, cumulative
year-to-date, or point-in-time. A standalone quarter is derived only by
subtracting a compatible cumulative predecessor (for example, the second
quarter equals the half-year cumulative figure minus the first quarter),
where compatibility requires the same company, currency, provider, source
concept and fiscal-year start; the derivation is named in the evidence.
Balance-sheet items are point-in-time and are never subtracted. Quarterly
figures are quarter rates: they are never annualised and never trended
against annual or cumulative figures. Growth, averages and trend
comparisons require immediately consecutive periods; a missing intervening
period yields an "insufficient data" result with the gap named, rather than
a comparison across the gap. Restated statements are stored as new versions
that supersede earlier versions, and an analysis uses only information
filed on or before its cutoff date, so historical results remain
reproducible and free of future-information leakage.

### Deterministic metric calculation

Twenty-six metrics are calculated deterministically (appendix catalogue):
growth, profitability, liquidity, leverage, cash-flow, efficiency and
valuation ratios, together with three named models. Representative
definitions are: gross margin = gross profit / revenue; return on equity =
net income / average shareholders' equity; current ratio = current assets /
current liabilities; debt-to-equity = interest-bearing debt /
shareholders' equity; interest coverage = operating income (EBIT) /
interest expense; free cash flow = operating cash flow − capital
expenditure; and price-to-earnings = share price / earnings per share.
Averages use the current and immediately preceding period. Two conventions
protect the reader from misleading figures. First, denominators that must
be positive for a ratio to be meaningful — equity, assets, revenue, current
liabilities, interest expense, earnings per share, book value per share,
EBITDA, enterprise value, invested capital and prior-period growth bases —
cause an "insufficient data" result when zero or negative, so a negative
price-to-earnings ratio or debt-to-equity ratio is never displayed as if it
were meaningful; loss numerators, such as a negative margin, still compute.
Second, the effective tax rate used in return on invested capital,
NOPAT / invested capital with NOPAT = EBIT × (1 − tax rate), is never
clamped: a rate outside [0, 1], or one derived from non-positive pre-tax
income, makes the metric unavailable rather than inventing a tax assumption.
All arithmetic uses decimal (base-10) arithmetic; rounding is applied only
for display and never feeds back into comparisons. Margins and growth rates
are stored as decimal fractions (0.02 denotes 2%).

### Named models

The Piotroski F-Score [5] sums nine binary signals: positive return on
assets; positive operating cash flow; rising return on assets; operating
cash flow exceeding net income; falling leverage, defined in the original
model as long-term debt divided by average total assets; rising current
ratio; no new share issuance; rising gross margin; and rising asset
turnover. The score is annual-only and requires the prior period; if any
signal cannot be evaluated the score is reported as insufficient data,
never as a partial score with missing signals counted as zero. The Altman
Z-Score [24], Z = 1.2X₁ + 1.4X₂ + 3.3X₃ + 0.6X₄ + 1.0X₅ where X₁ is working
capital/total assets, X₂ retained earnings/total assets, X₃ EBIT/total
assets, X₄ market value of equity/total liabilities and X₅ revenue/total
assets, is applied only to non-financial companies, for which it was
developed; for banks and other financial institutions it is reported as not
applicable, and the conventional 1.81/2.99 zone boundaries are presented as
distress-risk indication, not as a bankruptcy prediction. Total liabilities
are derived as total assets minus equity, an adaptation recorded in the
evidence. The Sloan accrual ratio [4], (net income − operating cash flow) /
average total assets, is presented as an earnings-quality signal only.

### Risk rules and threshold rationale

Eight deterministic rules flag liquidity, profitability, leverage,
free-cash-flow, margin-pressure, profit/cash-flow divergence,
revenue/receivables divergence and data-quality concerns. Each finding
records the rule, inputs, threshold, periods and threshold version, and
each rule distinguishes triggered, not triggered, insufficient data, not
applicable and not configured states; insufficient evidence is never
reported as safety. Thresholds are configurable without code changes
(FR-6). The team selected the following project-defined screening
parameters: current ratio below 1.2, quick ratio below 0.8, net margin
below 0.02, debt-to-equity above 2.0, interest coverage below 2.0,
free-cash-flow margin below 0.02, and two consecutive periods of margin
decline. These are early-warning screening values for an educational
system, not regulatory requirements or universal standards: textbook
"healthy" floors (for example a current ratio of 1.5–2.0) would flag
roughly half of sound companies, while the selected values flag genuinely
thin positions. A value exactly at a limit does not flag; exactly two
consecutive margin falls does flag, by the rule's definition. Because
industrial ratios do not describe banks, the liquidity, leverage and
free-cash-flow threshold tests do not apply to financial institutions,
while profitability, trend, divergence and data-quality rules still
evaluate. Known false-positive contexts — structurally thin-margin sectors,
retail liquidity models, deferred-revenue balance sheets, regulated-utility
leverage, growth-phase capital expenditure and quarterly seasonality — are
stated with each finding. [Activation state to update at insertion:
values decided and documented; configuration activation pending owner
approval, threshold legs report "not configured" until then.]

### Peer comparison, filing events and validation

Peer comparison shows the peer median and range over at least three
eligible peers of the same sector, with eligibility checked per peer for
currency, unit, duration, period and formula version; companies are never
ranked and no "best company" is named. Dated filing events — late-filing
notices and auditor-change or non-reliance current reports — are shown as
neutral evidence within a 365-day window ending at the analysis cutoff,
with source links; an auditor change or amendment is not presented as
evidence of distress or fraud, and an empty result is worded "none found in
the data checked". Financial correctness is validated against golden
reference fixtures for ten companies whose expected values are calculated
by an independent calculator sharing no code with the production engine;
expected values are never adjusted merely to make tests pass. Formula,
threshold and sector-mapping versions are recorded on every result, and
stored snapshots retain the versions they were computed with.

### Limitations

Implemented coverage is United States filings; Pakistan Stock Exchange
coverage is a product requirement whose data permission is pending, and no
Pakistani coverage is claimed. Single universal thresholds cannot fit every
sector; the named models inherit the populations of their original studies;
reported-lines-only inputs mean some legitimately derivable figures remain
unavailable; and one-off items flow into margins unadjusted. PostgreSQL
execution, live provider behaviour, native mobile parity, the user study
and the comparison baseline remain to be verified, so evaluation targets
are reported as targets, not results.
