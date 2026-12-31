---
id: DOC-FORMULAS
title: Metric Formulas
version: 0.3
status: draft
owner: TODO
last_updated: 2026-12-31
---

# Metric Formulas

## Status
Complete catalogue (FR-21, SRS section 3.9). Every metric the system calculates is
listed here with its definition, formula, inputs, source and a worked example.
This file and SRS section 3.9 say the same thing. If they disagree, the SRS Word
file wins — report the conflict.

## Rules and how to read this file
- All money figures in the worked examples are in $ million, unless a per-share
  figure is stated. They are for ONE made-up example company, and they are
  labelled "Example — illustrative numbers, not a real company". They are not
  real data and must never be shown to a user as a real analysis.
- Averages use this period and last period: average = (this period + last period) / 2.
- Every formula is deterministic. A metric with missing inputs, or one that does
  not apply to the company type, returns "not applicable" or "insufficient data"
  with a reason, never a guess.
- Golden tests compare each formula with a hand-calculated value (NFR-1, NFR-7).
  The golden test for a formula is written when the formula is built (build Step 5),
  and updated in the same change if the formula changes (FR-21.6).
- A formula with no documentation entry is not finished (FR-21.6).
- Metric IDs and applicability rules are registered in `config/metrics.yaml`.
- Reported lines only (decision D9(b)): a line item is stored exactly as the
  filing reports it. Gross profit is never derived as revenue minus cost, and
  no total is ever built by adding component lines. The only flexibility is
  an alternate XBRL tag name for the SAME reported line (for example
  `us-gaap:CostOfGoodsSold` for cost of goods sold, `ifrs-full:Revenue` for
  revenue, `us-gaap:PaymentsOfDividendsCommonStock` for cash dividends paid).
  The exact tag used is recorded on the statement (`item_sources`) and shown
  in the metric Evidence inputs as `current.<item>_source` /
  `prior.<item>_source`. A narrower or broader tag is never relabelled as the
  canonical line: depreciation alone is not depreciation and amortisation,
  dividends paid per share is not dividends declared per share, and a
  continuing-operations cash flow is not total operating cash flow. A fact is
  used only in its exact unit (statement currency, shares, or
  currency-per-share) and only when its period fits the filing (annual flow
  on a 10-K, quarter flow on a 10-Q income line, year-to-date cash flow on a
  10-Q, instant fact for a balance-sheet line). Anything else returns
  "insufficient data", never a guess.
- Sources: [3] SEC beginners' guide to financial statements (verified
  unpaginated 2026-12-31: https://www.sec.gov/investor/pubs/begfinstmtguide.htm ,
  sections "Balance Sheets", "Income Statements", "Earnings Per Share or EPS",
  "Cash Flow Statements", "Financial Statement Ratios and Calculations"; header
  Feb. 4, 2007, last reviewed Feb. 5, 2007; no edition/page claimed — its
  debt-to-equity wording uses total liabilities, unlike MET-011 interest-bearing
  debt only); [4] Sloan (1996); [5] Piotroski (2000); [24] Altman (1968);
  [25] Graham and Dodd, Security Analysis (1934, edition/pages BLOCKED, none
  invented). Accounting element definitions: FASB Concepts Statement No. 8,
  Chapter 4 (December 2021), paragraphs E16/E37/E61/E80/E81, verified
  2026-12-31 from the official FASB PDF — definitions only, not an authoritative
  ASC/IFRS standard paragraph, and no SRS number is assigned to it here.
  Reference numbers [3]/[4]/[5]/[24]/[25] match the SRS Word file.

## Growth
### Revenue growth
**What it measures:** How fast sales are growing from one period to the next.
**Formula:** (Revenue this period - Revenue last period) / Revenue last period
**Inputs:** Revenue from the income statement, this period and last period.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Revenue rose from $900m to $1,000m: (1,000 - 900) / 900 = 11.1%.
### Net income growth
**What it measures:** How fast profit after tax is growing from one period to the next.
**Formula:** (Net income this period - Net income last period) / Net income last period
**Inputs:** Net income from the income statement, this period and last period.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Net income rose from $100m to $120m: (120 - 100) / 100 = 20.0%.
## Profitability
### Gross margin
**What it measures:** How much of each rupee/dollar of sales is left after the direct cost of what was sold.
**Formula:** Gross profit / Revenue
**Inputs:** Gross profit and revenue from the income statement.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Gross profit $400m on revenue $1,000m: 400 / 1,000 = 40.0%.
### Operating margin
**What it measures:** How much of each rupee/dollar of sales is left after operating costs, before interest and tax.
**Formula:** Operating income (EBIT) / Revenue
**Inputs:** Operating income and revenue from the income statement.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Operating income $200m on revenue $1,000m: 200 / 1,000 = 20.0%.
### Net margin
**What it measures:** How much of each rupee/dollar of sales is left as profit after all costs, interest and tax.
**Formula:** Net income / Revenue
**Inputs:** Net income and revenue from the income statement.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Net income $120m on revenue $1,000m: 120 / 1,000 = 12.0%.
### Return on equity (ROE)
**What it measures:** How much profit the company makes for each rupee/dollar the owners have put in.
**Formula:** Net income / Average shareholders' equity
**Inputs:** Net income from the income statement; equity from the balance sheet, this period and last period.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Net income $120m on average equity $570m: 120 / 570 = 21.1%.
### Return on assets (ROA)
**What it measures:** How much profit the company makes for each rupee/dollar of assets it owns.
**Formula:** Net income / Average total assets
**Inputs:** Net income from the income statement; total assets from the balance sheet, this period and last period.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Net income $120m on average assets $1,450m: 120 / 1,450 = 8.3%.
### Return on invested capital (ROIC)
**What it measures:** How much profit the company makes on all the money invested in it, owners' money and borrowed money together.
**Formula:** NOPAT / Invested capital, where NOPAT = EBIT x (1 - tax rate) and Invested capital = Equity + Interest-bearing debt
**Inputs:** EBIT and tax rate from the income statement; equity and interest-bearing debt from the balance sheet.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** NOPAT is $200m x (1 - 25%) = $150m. Invested capital is $600m + $400m = $1,000m. 150 / 1,000 = 15.0%.
## Liquidity
### Current ratio
**What it measures:** Whether the company can pay its short-term bills with its short-term assets.
**Formula:** Current assets / Current liabilities
**Inputs:** Current assets and current liabilities from the balance sheet.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Current assets $500m / current liabilities $250m = 2.0.
### Quick ratio
**What it measures:** Whether the company can pay its short-term bills without selling its stock (inventory) first.
**Formula:** (Current assets - Inventory) / Current liabilities
**Inputs:** Current assets, inventory and current liabilities from the balance sheet.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** ($500m - $150m) / $250m = 1.4.
## Leverage
### Debt-to-equity
**What it measures:** How much the company owes compared with what the owners have put in.
**Formula:** Interest-bearing debt / Shareholders' equity
**Inputs:** Interest-bearing debt and equity from the balance sheet.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Debt $400m / equity $600m = 0.67.
### Debt-to-assets
**What it measures:** How much of the company's assets are paid for with borrowed money.
**Formula:** Interest-bearing debt / Total assets
**Inputs:** Interest-bearing debt and total assets from the balance sheet.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Debt $400m / total assets $1,500m = 26.7%.
### Interest coverage
**What it measures:** How many times the company's operating profit covers its interest bill.
**Formula:** EBIT / Interest expense
**Inputs:** EBIT and interest expense from the income statement.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** EBIT $200m / interest $20m = 10.0 times.
## Cash flow
### Operating cash flow
**What it measures:** The cash the business itself brings in from its normal work, before investing and borrowing.
**Formula:** Taken from the cash flow statement. It is a reported figure, not calculated by the system.
**Inputs:** Operating cash flow from the cash flow statement.
**Source:** [3] SEC beginners' guide to financial statements.
**Example — illustrative numbers, not a real company:** Operating cash flow is $180m, taken from the cash flow statement. It is a reported figure, not calculated.
### Free cash flow (FCF)
**What it measures:** The cash left after the company has paid for the equipment and property it needs to keep running.
**Formula:** Operating cash flow - Capital spending (capex)
**Inputs:** Operating cash flow and capital spending from the cash flow statement.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Operating cash flow $180m - capital spending $60m = $120m.
### Free cash flow margin
**What it measures:** How much of each rupee/dollar of sales is left as free cash.
**Formula:** Free cash flow / Revenue
**Inputs:** Free cash flow (see above) and revenue from the income statement.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Free cash flow $120m / revenue $1,000m = 12.0%.
## Efficiency
### Asset turnover
**What it measures:** How much sales the company makes for each rupee/dollar of assets it owns.
**Formula:** Revenue / Average total assets
**Inputs:** Revenue from the income statement; total assets from the balance sheet, this period and last period.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Revenue $1,000m / average assets $1,450m = 0.69.
### Inventory turnover
**What it measures:** How many times the company sells and replaces its stock in a period.
**Formula:** Cost of goods sold / Average inventory
**Inputs:** Cost of goods sold from the income statement; inventory from the balance sheet, this period and last period.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Cost of goods sold $600m / average inventory $140m = 4.3.
### Receivables turnover
**What it measures:** How many times the company collects the money its customers owe it in a period.
**Formula:** Revenue / Average trade receivables
**Inputs:** Revenue from the income statement; trade receivables from the balance sheet, this period and last period.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Revenue $1,000m / average receivables $110m = 9.1.
## Valuation
### Price-to-earnings (P/E)
**What it measures:** How much investors pay for each rupee/dollar of yearly profit.
**Formula:** Share price / Earnings per share, where Earnings per share = Net income / Shares outstanding
**Inputs:** Share price from the market-data provider; net income and shares outstanding from the filing.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Earnings per share is $120m / 10.0m shares = $12.00. Price $120 / $12.00 = 10.0.
### Price-to-book (P/B)
**What it measures:** How much investors pay for each rupee/dollar of the company's book value.
**Formula:** Share price / Book value per share, where Book value per share = Equity / Shares outstanding
**Inputs:** Share price from the market-data provider; equity and shares outstanding from the filing.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Book value per share is $600m / 10.0m shares = $60.00. Price $120 / $60.00 = 2.0.
### EV/EBITDA
**What it measures:** How much the whole company is valued at, compared with its yearly operating cash earnings.
**Formula:** Enterprise value / EBITDA, where Enterprise value = Market value of shares + Debt - Cash and EBITDA = EBIT + Depreciation and amortisation
**Inputs:** Share price from the market-data provider; debt, cash, EBIT, depreciation and amortisation from the filing.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Enterprise value is $1,200m + $400m - $100m = $1,500m. EBITDA is $200m + $50m = $250m. 1,500 / 250 = 6.0.
### Dividend yield
**What it measures:** How much cash dividend the investor gets each year for each rupee/dollar of share price.
**Formula:** Dividend per share / Share price
**Inputs:** Dividend per share from the filing or the market-data provider; share price from the market-data provider. When no dividend-per-share line is reported, cash dividends paid (`dividends_paid`, from `PaymentsOfDividendsCommonStock` when reported, else the `PaymentsOfDividends` total — the tag used is disclosed in the Evidence) divided by shares outstanding is used, as before.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Dividend per share $3.00 / price $120 = 2.5%.
## Named models
### Piotroski F-Score
**What it measures:** Nine simple yes/no signals from past statements. A higher score means a stronger company on these signals. Each signal is 1 point if true, 0 if false. Score 0-9.
**Formula:** F-Score = sum of 9 signals: (1) Return on assets > 0; (2) Operating cash flow > 0; (3) Return on assets higher than last period; (4) Operating cash flow > Net income; (5) Leverage lower than last period (long-term debt / average total assets — Piotroski's original signal); (6) Current ratio higher than last period; (7) No new shares issued; (8) Gross margin higher than last period; (9) Asset turnover higher than last period.
**Inputs:** Net income, total assets, operating cash flow, long-term debt, current assets, current liabilities, shares outstanding, gross profit and revenue, this period and last period.
**Source:** [5] Piotroski (2000).
**Example — illustrative numbers, not a real company:** In the example the company scores 8 of 9. It passes signals 1, 2, 3, 4, 5, 6, 8 and 9: signal 5 passes because leverage fell (380/1,350 ≈ 0.281 to 400/1,450 ≈ 0.276) even though debt rose. It fails signal 7 (shares rose from 9.5m to 10.0m).
### Altman Z-Score
**What it measures:** A combined score that estimates the chance of financial distress. Higher is safer. Above 2.99 is the safe zone, 1.81 to 2.99 is the grey zone, below 1.81 is the distress zone. Built for manufacturing companies; it does not apply to banks and other financial companies.
**Formula:** Z = 1.2 x X1 + 1.4 x X2 + 3.3 x X3 + 0.6 x X4 + 1.0 x X5, where X1 = Working capital / Total assets, X2 = Retained earnings / Total assets, X3 = EBIT / Total assets, X4 = Market value of equity / Total liabilities, X5 = Revenue / Total assets.
**Inputs:** Working capital, retained earnings, EBIT, revenue and total assets from the filing; market value of equity from the share price and shares outstanding.
**Source:** [24] Altman (1968).
**Example — illustrative numbers, not a real company:** X1 = 250 / 1,500 = 0.167; X2 = 300 / 1,500 = 0.200; X3 = 200 / 1,500 = 0.133; X4 = 1,200 / 900 = 1.333; X5 = 1,000 / 1,500 = 0.667. Z = 1.2(0.167) + 1.4(0.200) + 3.3(0.133) + 0.6(1.333) + 1.0(0.667) = 2.39. That is in the grey zone (1.81 to 2.99).
### Sloan accrual ratio
**What it measures:** How much of the profit is accruals (accounting profit) rather than cash. When profit is much higher than cash flow, the earnings are less likely to last. A negative value means cash flow is higher than profit.
**Formula:** (Net income - Operating cash flow) / Average total assets
**Inputs:** Net income from the income statement; operating cash flow from the cash flow statement; total assets from the balance sheet, this period and last period.
**Source:** [4] Sloan (1996).
**Example — illustrative numbers, not a real company:** (120 - 180) / 1,450 = -4.1%. Cash flow is higher than profit, so accruals are negative.
## Risk rules
The 8 risk rules (`RULE-001` to `RULE-008`) are documented in full in
[risk-rules.md](risk-rules.md) (and SRS section 3.9), with thresholds registered in
`config/risk_rules.yaml`.

## Applicability
Not every metric fits every company. A bank and a software firm are not judged
by the same set of ratios. Altman Z-Score does not apply to banks and other
financial companies. Where a metric does not fit, the system returns
"not applicable" with a reason (FR-4).


## RM-06 conventions (formula version 1.1.0, 2026-12-23)

- **Duration is explicit per line item** (`item_durations`): annual,
  quarterly (standalone), cumulative (year-to-date), point-in-time, or
  unknown (legacy, never assumed). A standalone quarter is derived only
  as cumulative minus the compatible cumulative predecessor (Q2 = H1 − Q1,
  Q3 = 9M − H1) with same company/currency/provider/source concept and
  fiscal-year start; the derivation is named in Evidence. Without a
  compatible predecessor the flow is withheld and dependent metrics are
  `insufficient_data`. Balance-sheet items, DPS and tax rate are never
  subtracted. Quarterly figures are quarter rates, never annualised, and
  never trended against annual or cumulative figures.
- **Gaps are never bridged:** growth, averages, Piotroski and trends need
  immediately consecutive periods (annual 300–430 days, quarterly 60–120);
  a missing intervening period is `insufficient_data` with the gap named.
  Annual growth is year-on-year; quarterly growth is quarter-on-quarter.
- **Negative/zero denominators fail closed:** equity, assets, revenue,
  current liabilities, interest expense, EPS, book value per share,
  EBITDA, enterprise value, invested capital and prior-period growth
  bases must be positive, otherwise `insufficient_data` — a negative
  debt-to-equity or P/E is never shown as a meaningful ratio. Loss
  numerators (negative margin, negative EBIT coverage, negative OCF/FCF)
  still compute. Magnitude items (capex, debt, inventory) reported
  negative are rejected, never `abs()`-corrected.
- **Tax rate is never clamped:** a direct or derived rate outside
  [0, 1], or derived from non-positive pre-tax income, makes ROIC
  `insufficient_data`.
- **Named models:** Piotroski and Altman are annual-only. Piotroski
  signal 5 is the original leverage test (above); signal 7 restates
  prior shares by a reported split factor when one exists — without
  split data a split cannot be distinguished from issuance (documented
  limitation). Altman does not apply to Financials (`not_applicable`);
  an Unknown sector is `insufficient_data` because non-financial
  applicability cannot be proven. Total liabilities are derived as
  assets − equity (the equity tag may include non-controlling interests;
  the tag is disclosed in Evidence) — an adaptation of the original.
  ROIC uses ending invested capital per this catalogue (adaptation).
- **Sector:** canonical sectors come from `config/sic_sectors.yaml`
  (SEC SIC code/range/description; JPM/BAC 6021 → Financials). Unmapped
  or ambiguous classifications are explicit `Unknown`, never the raw
  description; the config carries an empty `psx_sector` extension block
  so a Pakistan adapter adds its own labels without inheriting SEC
  meanings.
- **Versioning:** the formula version lives in `config/metrics.yaml`
  (1.1.0); snapshots retain the version they were computed with.
