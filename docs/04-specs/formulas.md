---
id: DOC-FORMULAS
title: Metric Formulas
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Metric Formulas

## Status
Complete catalogue (FR-21, SRS section 3.9). Every metric the system calculates is
listed here with its definition, formula, inputs, source and a worked example.
This file and SRS section 3.9 say the same thing. If they disagree, the SRS Word
file wins — report the conflict.

## How to read this file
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

## Rules
- Each formula is deterministic and documented.
- A metric with missing inputs, or one that does not apply to the company type, returns
  "not applicable" or "insufficient data" with a reason, never a guess.
- Golden tests compare each formula with a hand-calculated value (NFR-1, NFR-7).
- A formula with no documentation entry is not finished (FR-21.6).
- Sources: [3] SEC beginners' guide to financial statements; [4] Sloan (1996);
  [5] Piotroski (2000); [24] Altman (1968); [25] Graham and Dodd, Security Analysis (1934).
  Reference numbers match the SRS Word file.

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
**Inputs:** Dividend per share from the filing or the market-data provider; share price from the market-data provider.
**Source:** [25] Graham and Dodd; standard ratio, see also [3].
**Example — illustrative numbers, not a real company:** Dividend per share $3.00 / price $120 = 2.5%.
## Named models
### Piotroski F-Score
**What it measures:** Nine simple yes/no signals from past statements. A higher score means a stronger company on these signals. Each signal is 1 point if true, 0 if false. Score 0-9.
**Formula:** F-Score = sum of 9 signals: (1) Return on assets > 0; (2) Operating cash flow > 0; (3) Return on assets higher than last period; (4) Operating cash flow > Net income; (5) Long-term debt lower than last period; (6) Current ratio higher than last period; (7) No new shares issued; (8) Gross margin higher than last period; (9) Asset turnover higher than last period.
**Inputs:** Net income, total assets, operating cash flow, long-term debt, current assets, current liabilities, shares outstanding, gross profit and revenue, this period and last period.
**Source:** [5] Piotroski (2000).
**Example — illustrative numbers, not a real company:** In the example the company scores 7 of 9. It passes signals 1, 2, 3, 4, 6, 8 and 9. It fails signal 5 (debt rose from $380m to $400m) and signal 7 (shares rose from 9.5m to 10.0m).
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
## Risk rules (summary)
The 8 risk rules are documented in full in `risk-rules.md` and in SRS section 3.9.
- **RULE-001 Liquidity risk:** Checks whether the company can pay its short-term bills. Test: Current ratio is below its config value, or quick ratio is below its config value. Threshold: Config value, provisional - confirm with supervisor.
- **RULE-002 Profitability risk:** Checks whether the company is losing money or its profit is very thin. Test: Net margin is below its config value, or net income is negative. Threshold: Config value, provisional - confirm with supervisor.
- **RULE-003 Leverage risk:** Checks whether the company owes too much compared with what the owners put in. Test: Debt-to-equity is above its config value, or interest coverage is below its config value. Threshold: Config value, provisional - confirm with supervisor.
- **RULE-004 Free cash flow risk:** Checks whether the company is left with no free cash after paying for what it needs. Test: Free cash flow is negative, or free cash flow margin is below its config value. Threshold: Config value, provisional - confirm with supervisor.
- **RULE-005 Margin pressure:** Checks whether margins are falling over recent periods. Test: Gross margin or operating margin falls for a set number of periods in a row (number of periods is a config value). Threshold: Config value, provisional - confirm with supervisor.
- **RULE-006 Divergence - profit up, cash down:** Checks the opposite signal: net income rises while operating cash flow falls in the same period. Test: Net income rises from last period and operating cash flow falls from last period. Threshold: No threshold. The test is a direction check on two periods.
- **RULE-007 Divergence - sales up, cash down:** Checks the opposite signal: revenue rises while operating cash flow falls, or receivables grow faster than revenue. Test: Revenue rises from last period and operating cash flow falls, or receivables growth is higher than revenue growth. Threshold: No threshold. The test is a direction check on two periods.
- **RULE-008 Data quality:** Checks whether the data behind a metric or a rule is missing, stale or inconsistent. Test: A needed input is missing, a filing is stale, or a check in FR-3 fails for that input. Threshold: No threshold. The test is the FR-3 validation result.

## Applicability
Not every metric fits every company. A bank and a software firm are not judged
by the same set of ratios. Altman Z-Score does not apply to banks and other
financial companies. Where a metric does not fit, the system returns
"not applicable" with a reason (FR-4).
