# Formula and risk-rule catalogue (methodology page)

Versioned record: `config/methodology_catalogue.yaml` (catalogue 1.1.0, formula version 1.1.0, threshold version 1.0.0-project-defined). This page is the human-readable methodology page for every formula and risk rule; the YAML is the machine-checked record and CI fails on drift between them, `config/metrics.yaml`, `config/risk_rules.yaml` and the specs. Worked examples use illustrative numbers for one made-up company ($ million unless per-share) and must never be shown as a real analysis. Valuation examples (MET-020–MET-023, and Altman X4) are arithmetic only: a real-price example is **blocked** while the primary price provider is TBD.

## References

- **REF-SEC [3]** — U.S. Securities and Exchange Commission, *Beginners' Guide to Financial Statements*, sec.gov investor publication (page header Feb. 4, 2007; footer "Last Reviewed or Updated: Feb. 5, 2007") — status: `verified_unpaginated`, checked 2026-12-31 at https://www.sec.gov/investor/pubs/begfinstmtguide.htm . Sections cited: "Balance Sheets", "Income Statements", "Earnings Per Share or EPS", "Cash Flow Statements", "Financial Statement Ratios and Calculations". Unpaginated: no edition or page is claimed. Note: the guide's debt-to-equity wording uses total liabilities; MET-011 uses interest-bearing debt only, an adaptation disclosed on that record.
- **REF-FASB-CON8** (no SRS number assigned) — Financial Accounting Standards Board, *Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements* (December 2021) — status: `verified_unpaginated`, checked 2026-12-31 at https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true . Definition paragraphs inspected: E16 (asset), E37 (liability), E61 (equity or net assets), E80 (revenues), E81 (expenses). Accounting element definitions only: Concepts Statements are not authoritative accounting standards, so this is never an ASC/IFRS standard-paragraph citation.
- **REF-SLOAN [4]** — Sloan, R. G., *Do Stock Prices Fully Reflect Information in Accruals and Cash Flows About Future Earnings?*, The Accounting Review, 71(3), 289-315 (1996), pp. 289-315, DOI 10.2308/tar-9608042309 — status: `verified`.
- **REF-PIOTROSKI [5]** — Piotroski, J. D., *Value Investing: The Use of Historical Financial Statement Information to Separate Winners from Losers*, Journal of Accounting Research, 38 (Supplement), 1-41 (2000), pp. 1-41, DOI 10.2307/2672906 — status: `verified`.
- **REF-ALTMAN [24]** — Altman, E. I., *Financial Ratios, Discriminant Analysis and the Prediction of Corporate Bankruptcy*, The Journal of Finance, 23(4), 589-609 (1968), pp. 589-609, DOI 10.1111/j.1540-6261.1968.tb00843.x — status: `verified`.
- **REF-GRAHAM-DODD [25]** — Graham, B. and Dodd, D., *Security Analysis* (1934) — status: `blocked_inaccessible_edition`. No edition, publisher, chapter, page or ISBN was verified from a lawfully accessible copy actually consulted; none invented. Bibliographic candidate to obtain and inspect: *Security Analysis*, Seventh Edition (McGraw Hill, 2023, ISBN 9781264932405, edited by Seth A. Klarman) — identity checked 2027-01-01 against library/publisher listings (NYPL research catalog, Google Books); the copy itself was not inspected, so chapter/page citations remain blocked. Standard-ratio attribution only until the exact edition consulted is inspected.

Authoritative accounting-standard paragraph citations (ASC/IFRS) remain **blocked**: no lawfully accessible standards edition actually consulted is recorded, so none is claimed. REF-FASB-CON8 above verifies element definitions only and does not close that block.

## Formulas

### MET-001 — Revenue growth

- Expression: `(revenue_current - revenue_prior) / revenue_prior`
- Variables: revenue_current, revenue_prior; units: ratio (shown as %); period: consecutive comparable periods; annual YoY, quarterly QoQ.
- Denominator: prior revenue must be > 0, else insufficient_data. Missing data: missing either period or a gap -> insufficient_data, never bridged.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Growth from a small base looks large; one period is not a trend. Adaptation: None.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `(1000 - 900) / 900 = 0.1111111111` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_growth.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-002 — Net income growth

- Expression: `(net_income_current - net_income_prior) / net_income_prior`
- Variables: net_income_current, net_income_prior; units: ratio (shown as %); period: consecutive comparable periods.
- Denominator: prior net income must be > 0, else insufficient_data (a swing from a loss is not a meaningful %). Missing data: missing/gap -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: One-off items can dominate; read with cash flow. Adaptation: None.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `(120 - 100) / 100 = 0.2` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_growth.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-003 — Gross margin

- Expression: `gross_profit / revenue`
- Variables: gross_profit, revenue; units: ratio (shown as %); period: same reported period.
- Denominator: revenue must be > 0. Missing data: gross profit only when reported (never revenue minus cost); otherwise insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Not comparable where gross profit presentation differs. Adaptation: Reported-lines-only: no derived gross profit.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `400 / 1000 = 0.4` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_profitability.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-004 — Operating margin

- Expression: `operating_income_ebit / revenue`
- Variables: operating_income_ebit, revenue; units: ratio (shown as %); period: same reported period.
- Denominator: revenue must be > 0; negative EBIT still computes. Missing data: missing EBIT/revenue -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Operating-income presentation varies by filer. Adaptation: EBIT is the reported operating income line.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `200 / 1000 = 0.2` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_profitability.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-005 — Net margin

- Expression: `net_income / revenue`
- Variables: net_income, revenue; units: ratio (shown as %); period: same reported period.
- Denominator: revenue must be > 0; negative net income still computes. Missing data: missing -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Includes interest, tax and one-offs. Adaptation: None.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `120 / 1000 = 0.12` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_profitability.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-006 — Return on equity (ROE)

- Expression: `net_income / average_shareholders_equity`
- Variables: net_income, equity_current, equity_prior; units: ratio (shown as %); period: flow period with average of current+prior equity.
- Denominator: average equity must be > 0, else insufficient_data. Missing data: missing prior equity/gap -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Buybacks and high leverage inflate ROE. Adaptation: Two-point average (current+prior)/2.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `120 / 570 = 0.2105263158` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_profitability.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-007 — Return on assets (ROA)

- Expression: `net_income / average_total_assets`
- Variables: net_income, total_assets_current, total_assets_prior; units: ratio (shown as %); period: flow period with average assets.
- Denominator: average assets must be > 0. Missing data: missing prior assets/gap -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Asset age and write-downs affect comparability. Adaptation: Two-point average.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `120 / 1450 = 0.0827586207` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_profitability.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-008 — Return on invested capital (ROIC)

- Expression: `ebit * (1 - tax_rate) / (equity + interest_bearing_debt)`
- Variables: ebit, tax_rate, equity, interest_bearing_debt; units: ratio (shown as %); period: flow period; ending invested capital.
- Denominator: invested capital must be > 0; tax rate outside [0,1] or from non-positive pre-tax income -> insufficient_data; tax rate never clamped. Missing data: missing tax rate/EBIT/debt/equity -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Tax-rate derivation is sensitive; ending capital ignores intra-period changes. Adaptation: Ending (not average) invested capital, disclosed in formulas.md.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `200 * (1 - 0.25) / (600 + 400) = 0.15` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_profitability.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-009 — Current ratio

- Expression: `current_assets / current_liabilities`
- Variables: current_assets, current_liabilities; units: multiple (x); period: point in time (balance-sheet date).
- Denominator: current liabilities must be > 0. Missing data: missing -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Deferred revenue and fast inventory turnover depress it without cash risk (see D103 sensitivity note). Adaptation: None.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `500 / 250 = 2` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_liquidity.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-010 — Quick ratio

- Expression: `(current_assets - inventory) / current_liabilities`
- Variables: current_assets, inventory, current_liabilities; units: multiple (x); period: point in time.
- Denominator: current liabilities must be > 0; negative inventory rejected, never abs()-corrected. Missing data: missing inventory -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Receivables quality is not tested by this ratio. Adaptation: None.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `(500 - 150) / 250 = 1.4` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_liquidity.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-011 — Debt-to-equity

- Expression: `interest_bearing_debt / shareholders_equity`
- Variables: interest_bearing_debt, shareholders_equity; units: multiple (x); period: point in time.
- Denominator: equity must be > 0, else insufficient_data (never a negative ratio shown as meaningful). Missing data: missing -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Book equity is shrunk by buybacks; leases/pensions may sit outside interest-bearing debt. Adaptation: Interest-bearing debt only, not total liabilities.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `400 / 600 = 0.6666666667` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_leverage.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-012 — Debt-to-assets

- Expression: `interest_bearing_debt / total_assets`
- Variables: interest_bearing_debt, total_assets; units: ratio (shown as %); period: point in time.
- Denominator: total assets must be > 0. Missing data: missing -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Book assets, not market value. Adaptation: Interest-bearing debt only.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `400 / 1500 = 0.2666666667` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_leverage.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-013 — Interest coverage

- Expression: `ebit / interest_expense`
- Variables: ebit, interest_expense; units: multiple (x); period: same reported period.
- Denominator: interest expense must be > 0; negative EBIT still computes. Missing data: missing/zero interest -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Capitalised interest may be excluded by the filer presentation. Adaptation: None.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `200 / 20 = 10` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_leverage.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-014 — Operating cash flow

- Expression: `reported operating cash flow (not calculated)`
- Variables: operating_cash_flow; units: currency (statement currency); period: reported flow period; cumulative YTD never mixed with standalone quarter.
- Denominator: no denominator. Missing data: missing reported line -> insufficient_data; continuing-operations cash flow is never relabelled as total.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Working-capital swings make one period noisy. Adaptation: Reported figure only.
- References: REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `180 = 180` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_cash_flow.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-015 — Free cash flow (FCF)

- Expression: `operating_cash_flow - capital_expenditure`
- Variables: operating_cash_flow, capital_expenditure; units: currency; period: same reported flow period.
- Denominator: no denominator; negative capex rejected, never abs()-corrected. Missing data: missing OCF/capex -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Capex timing is lumpy; growth vs maintenance capex not separated. Adaptation: None.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `180 - 60 = 120` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_cash_flow.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-016 — Free cash flow margin

- Expression: `free_cash_flow / revenue`
- Variables: free_cash_flow, revenue; units: ratio (shown as %); period: same reported period.
- Denominator: revenue must be > 0; negative FCF still computes. Missing data: missing FCF inputs/revenue -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Inherits FCF lumpiness. Adaptation: Derived from MET-015, itself derived; both steps in Evidence.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `120 / 1000 = 0.12` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_cash_flow.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-017 — Asset turnover

- Expression: `revenue / average_total_assets`
- Variables: revenue, total_assets_current, total_assets_prior; units: multiple (x); period: flow period with average assets.
- Denominator: average assets must be > 0. Missing data: missing prior assets/gap -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Asset-light models score high by construction. Adaptation: Two-point average.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `1000 / 1450 = 0.6896551724` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_efficiency.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-018 — Inventory turnover

- Expression: `cost_of_goods_sold / average_inventory`
- Variables: cost_of_goods_sold, inventory_current, inventory_prior; units: multiple (x); period: flow period with average inventory.
- Denominator: average inventory must be > 0; negative inventory rejected. Missing data: missing COGS/inventory -> insufficient_data; same-line alternate COGS tag disclosed in Evidence.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Seasonality distorts a single period. Adaptation: Two-point average; same-line tag flexibility disclosed.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `600 / 140 = 4.2857142857` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_efficiency.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-019 — Receivables turnover

- Expression: `revenue / average_trade_receivables`
- Variables: revenue, receivables_current, receivables_prior; units: multiple (x); period: flow period with average receivables.
- Denominator: average receivables must be > 0. Missing data: missing -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Factoring/securitisation can flatter it. Adaptation: Two-point average.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `1000 / 110 = 9.0909090909` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_efficiency.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-020 — Price-to-earnings (P/E)

- Expression: `share_price / (net_income / shares_outstanding)`
- Variables: share_price, net_income, shares_outstanding; units: multiple (x); period: price as-of date with latest reported period; price provider TBD.
- Denominator: EPS must be > 0, else insufficient_data. Missing data: no licensed price -> insufficient_data; raw close never displayed/exported.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Earnings quality and one-offs drive the denominator; no advice or target is derived. Adaptation: EPS derived as net income / shares outstanding.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `120 / (120 / 10) = 10` — status `blocked_price_provider_tbd`. Real-price worked example blocked: primary price provider is TBD and no licensed price may be invented; arithmetic above uses the illustrative catalogue numbers only.
- Tests: `backend/tests/unit/m3_analysis/test_valuation.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-021 — Price-to-book (P/B)

- Expression: `share_price / (equity / shares_outstanding)`
- Variables: share_price, equity, shares_outstanding; units: multiple (x); period: price as-of date; provider TBD.
- Denominator: book value per share must be > 0. Missing data: no licensed price -> insufficient_data; raw close withheld.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Book value understates intangible-heavy firms. Adaptation: Book value per share derived as equity / shares.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `120 / (600 / 10) = 2` — status `blocked_price_provider_tbd`. Real-price worked example blocked: primary price provider is TBD and no licensed price may be invented; arithmetic above uses the illustrative catalogue numbers only.
- Tests: `backend/tests/unit/m3_analysis/test_valuation.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-022 — EV/EBITDA

- Expression: `(market_capitalisation + interest_bearing_debt - cash) / (ebit + depreciation_amortisation)`
- Variables: share_price, shares_outstanding, interest_bearing_debt, cash, ebit, depreciation_amortisation; units: multiple (x); period: price as-of date; provider TBD.
- Denominator: EBITDA and enterprise value must be > 0. Missing data: reported D&A only (Depreciation alone never relabelled); no price -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Debt/cash are book values at period end, price is as-of a later date. Adaptation: Market cap derived as price x shares; EBITDA as EBIT + reported D&A.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `(1200 + 400 - 100) / (200 + 50) = 6` — status `blocked_price_provider_tbd`. Real-price worked example blocked: primary price provider is TBD and no licensed price may be invented; arithmetic above uses the illustrative catalogue numbers only.
- Tests: `backend/tests/unit/m3_analysis/test_valuation.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-023 — Dividend yield

- Expression: `dividend_per_share / share_price`
- Variables: dividend_per_share, share_price; units: ratio (shown as %); period: declared DPS with price as-of date; provider TBD.
- Denominator: share price must be > 0. Missing data: fallback: cash dividends paid / shares outstanding, tag disclosed; no price -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Past dividend is not a promise of a future one. Adaptation: Disclosed fallback when no DPS line is reported.
- References: REF-GRAHAM-DODD, REF-SEC, REF-FASB-CON8 (`blocked_book_edition_pages`).
- Worked example (illustrative, not a real company): `3 / 120 = 0.025` — status `blocked_price_provider_tbd`. Real-price worked example blocked: primary price provider is TBD and no licensed price may be invented; arithmetic above uses the illustrative catalogue numbers only.
- Tests: `backend/tests/unit/m3_analysis/test_valuation.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-024 — Piotroski F-Score

- Expression: `sum of 9 binary signals (ROA>0, OCF>0, ROA up, OCF>net income, leverage down, current ratio up, no new shares, gross margin up, asset turnover up)`
- Variables: net_income, total_assets, operating_cash_flow, long_term_debt, current_assets, current_liabilities, shares_outstanding, gross_profit, revenue; units: score 0-9; period: annual only, consecutive periods.
- Denominator: signal denominators follow the component rules; any missing signal input -> insufficient_data for the score. Missing data: reported gross profit required for signal 8; gaps never bridged.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Original sample was value stocks; a score is a screen, not advice. Signal 7 cannot distinguish a split from issuance without split data (documented limitation). Adaptation: Signal 5 uses Piotroski's original long-term-debt/average-assets leverage; signal 7 restates prior shares by a reported split factor when one exists.
- References: REF-PIOTROSKI (`verified_primary`).
- Worked example (illustrative, not a real company): `1 + 1 + 1 + 1 + 1 + 1 + 0 + 1 + 1 = 8` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_named_models.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-025 — Altman Z-Score

- Expression: `1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 1.0*X5; X1=working capital/total assets, X2=retained earnings/total assets, X3=EBIT/total assets, X4=market value of equity/total liabilities, X5=revenue/total assets`
- Variables: working_capital, retained_earnings, ebit, revenue, total_assets, market_value_of_equity, total_liabilities; units: score (zones: below 1.81, 1.81-2.99, above 2.99); period: annual only.
- Denominator: total assets and total liabilities must be > 0. Missing data: Financials -> not_applicable; Unknown sector -> insufficient_data; X4 needs a licensed price (provider TBD).
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: Original sample: publicly held manufacturers; do not claim universal validity. Adaptation: X5 coefficient 1.0 is a rounding of Altman's 0.999 (disclosed); total liabilities derived as assets minus equity (equity tag may include non-controlling interests, disclosed); annual-only; Financials excluded.
- References: REF-ALTMAN (`verified_primary`).
- Worked example (illustrative, not a real company): `1.2*(250/1500) + 1.4*(300/1500) + 3.3*(200/1500) + 0.6*(1200/900) + 1.0*(1000/1500) = 2.3866666667` — status `partial_price_dependent_x4`. X4 uses market value of equity, so a real-company example also needs a licensed price (provider TBD); arithmetic above is illustrative only.
- Tests: `backend/tests/unit/m3_analysis/test_named_models.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### MET-026 — Sloan accrual ratio

- Expression: `(net_income - operating_cash_flow) / average_total_assets`
- Variables: net_income, operating_cash_flow, total_assets_current, total_assets_prior; units: ratio (shown as %); period: flow period with average assets.
- Denominator: average assets must be > 0. Missing data: missing/gap -> insufficient_data.
- Precision: Decimal arithmetic; exact stored value in Evidence/export, plain rounded display on screens (percent/multiple/score/currency per metric kind). Worked-example result below is rounded to 10 decimal places for checking.
- Limitations: A simplified cash-flow accrual measure; sign/magnitude need period context. Adaptation: Adapted from Sloan (1996): simplified cash-flow accrual ratio, NOT Sloan's balance-sheet accrual decomposition; must be cited as adapted from.
- References: REF-SLOAN (`verified_primary`).
- Worked example (illustrative, not a real company): `(120 - 180) / 1450 = -0.0413793103` — status `worked_example_illustrative`.
- Tests: `backend/tests/unit/m3_analysis/test_named_models.py`, `backend/tests/golden/test_m3_golden.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

## Risk rules

Thresholds for RULE-001–RULE-005 are project-defined screening parameters (D103): chosen by this project, never attributed to a reference author, regulator, or universal standard.

### RULE-001 — Liquidity risk

- Test: current ratio < min_current_ratio OR quick ratio < min_quick_ratio.
- Thresholds: {'min_current_ratio': 1.2, 'min_quick_ratio': 0.8} — project_defined_screening (D103, 2026-12-24) - chosen by this project, NOT attributed to Graham & Dodd, SEC, Sloan or any regulator; not a regulatory or universal healthy-company standard.
- Sector: Financials excluded (rule-level); Unknown still judged. Missing data: Missing/unjudgeable leg with no leg firing -> insufficient_data, never a clean pass; equality at a limit never fires a below-minimum/above-maximum leg.
- Sensitivity: Current ratio 1.19 fires, exactly 1.2 does not; quick ratio 0.79 fires, exactly 0.8 does not. Golden-company sensitivity: current-ratio leg fired 11/24 computed values (AAPL/AMZN/JNJ/GE) - documented false-positive caveat in D103; quick leg 1/21.
- References: REF-GRAHAM-DODD, REF-SEC — Standard-ratio background only; threshold values are project-chosen and must never be attributed to the reference author.
- Tests: `backend/tests/unit/m4_risk/test_rule_001_liquidity.py`, `backend/tests/unit/m4_risk/test_thresholds.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### RULE-002 — Profitability risk

- Test: net margin < min_net_margin OR net income < 0.
- Thresholds: {'min_net_margin': 0.02} — project_defined_screening (D103, 2026-12-24) - chosen by this project, NOT attributed to Graham & Dodd, SEC, Sloan or any regulator; not a regulatory or universal healthy-company standard.
- Sector: All sectors. Missing data: Missing/unjudgeable leg with no leg firing -> insufficient_data, never a clean pass; equality at a limit never fires a below-minimum/above-maximum leg.
- Sensitivity: Net margin 0.019 fires, exactly 0.02 does not (threshold leg); negative net income fires regardless. Golden sensitivity: 2/30.
- References: REF-GRAHAM-DODD, REF-SEC — Standard-ratio background only; threshold values are project-chosen and must never be attributed to the reference author.
- Tests: `backend/tests/unit/m4_risk/test_rule_002_profitability.py`, `backend/tests/unit/m4_risk/test_thresholds.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### RULE-003 — Leverage risk

- Test: debt-to-equity > max_debt_to_equity OR interest coverage < min_interest_coverage OR equity <= 0.
- Thresholds: {'max_debt_to_equity': 2.0, 'min_interest_coverage': 2.0} — project_defined_screening (D103, 2026-12-24) - chosen by this project, NOT attributed to Graham & Dodd, SEC, Sloan or any regulator; not a regulatory or universal healthy-company standard.
- Sector: Financials excluded (rule-level, including threshold-free equity leg - documented deviation). Missing data: Missing/unjudgeable leg with no leg firing -> insufficient_data, never a clean pass; equality at a limit never fires a below-minimum/above-maximum leg.
- Sensitivity: Debt/equity 2.01 fires, exactly 2.0 does not; coverage 1.99 fires, exactly 2.0 does not. Golden: debt/equity 2/30, coverage 0/15.
- References: REF-GRAHAM-DODD, REF-SEC — Standard-ratio background only; threshold values are project-chosen and must never be attributed to the reference author.
- Tests: `backend/tests/unit/m4_risk/test_rule_003_leverage.py`, `backend/tests/unit/m4_risk/test_thresholds.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### RULE-004 — Free cash flow risk

- Test: free cash flow < 0 OR FCF margin < min_fcf_margin.
- Thresholds: {'min_fcf_margin': 0.02} — project_defined_screening (D103, 2026-12-24) - chosen by this project, NOT attributed to Graham & Dodd, SEC, Sloan or any regulator; not a regulatory or universal healthy-company standard.
- Sector: Financials excluded (rule-level). Missing data: Missing/unjudgeable leg with no leg firing -> insufficient_data, never a clean pass; equality at a limit never fires a below-minimum/above-maximum leg.
- Sensitivity: FCF margin 0.019 fires, exactly 0.02 does not; negative FCF fires regardless. Golden: 1/24.
- References: REF-GRAHAM-DODD, REF-SEC — Standard-ratio background only; threshold values are project-chosen and must never be attributed to the reference author.
- Tests: `backend/tests/unit/m4_risk/test_rule_004_free_cash_flow.py`, `backend/tests/unit/m4_risk/test_thresholds.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### RULE-005 — Margin pressure

- Test: gross margin OR operating margin falls for consecutive_declining_periods consecutive computed periods.
- Thresholds: {'consecutive_declining_periods': 2} — project_defined_screening (D103, 2026-12-24) - chosen by this project, NOT attributed to Graham & Dodd, SEC, Sloan or any regulator; not a regulatory or universal healthy-company standard.
- Sector: All sectors; missing/uncomputed margin breaks the run, never bridged. Missing data: Missing/unjudgeable leg with no leg firing -> insufficient_data, never a clean pass; equality at a limit never fires a below-minimum/above-maximum leg.
- Sensitivity: Exactly 2 falls (3 values) fires; 1 fall or a flat margin does not. Golden: 0/10 companies.
- References: REF-GRAHAM-DODD, REF-SEC — Standard-ratio background only; threshold values are project-chosen and must never be attributed to the reference author.
- Tests: `backend/tests/unit/m4_risk/test_rule_005_margin_pressure.py`, `backend/tests/unit/m4_risk/test_thresholds.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### RULE-006 — Divergence - profit up, cash down

- Test: net income rises AND operating cash flow falls vs prior consecutive period.
- Thresholds: none — no threshold (directional/validation rule).
- Sector: All sectors; needs consecutive periods, matching type/currency, standalone flows. Missing data: Missing/unjudgeable leg with no leg firing -> insufficient_data, never a clean pass; equality at a limit never fires a below-minimum/above-maximum leg.
- Sensitivity: No threshold to vary: sensitivity is directional - reversing either leg (income down or cash up) does not fire; missing prior period is insufficient_data, never a pass.
- References: REF-SLOAN — Background reference only; the rule test is project-defined.
- Tests: `backend/tests/unit/m4_risk/test_rule_006_profit_cash_divergence.py`, `backend/tests/unit/m4_risk/test_thresholds.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### RULE-007 — Divergence - sales up, cash down

- Test: (revenue rises AND operating cash flow falls) OR receivables growth > revenue growth.
- Thresholds: none — no threshold (directional/validation rule).
- Sector: All sectors; legs judged independently, missing receivables never suppresses the cash leg. Missing data: Missing/unjudgeable leg with no leg firing -> insufficient_data, never a clean pass; equality at a limit never fires a below-minimum/above-maximum leg.
- Sensitivity: No threshold: each leg alone fires; neither leg firing with a leg unjudgeable is insufficient_data.
- References: REF-SLOAN — Background reference only; the rule test is project-defined.
- Tests: `backend/tests/unit/m4_risk/test_rule_007_sales_cash_divergence.py`, `backend/tests/unit/m4_risk/test_thresholds.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

### RULE-008 — Data quality

- Test: needed input missing/stale/inconsistent or validation check fails for that input.
- Thresholds: none — no threshold (directional/validation rule).
- Sector: All sectors; disabled price provider/missing credentials is not_configured, not corrupt data. Missing data: Missing/unjudgeable leg with no leg firing -> insufficient_data, never a clean pass; equality at a limit never fires a below-minimum/above-maximum leg.
- Sensitivity: No threshold: unavailable/stale/invalid inputs fire as data_quality; a clean validation does not.
- References: none claimed — Background reference only; the rule test is project-defined.
- Tests: `backend/tests/unit/m4_risk/test_rule_008_data_quality.py`, `backend/tests/unit/m4_risk/test_thresholds.py`, `backend/tests/architecture/test_methodology_catalogue.py`.

## Derived inputs and calculations

- **DERIVED-AVERAGE Two-point average** (`implemented`): (current + prior) / 2 for equity/assets/inventory/receivables denominators Source: `docs/04-specs/formulas.md; backend/app/modules/m3_analysis`.
- **DERIVED-GROWTH Growth / change** (`implemented`): (current - prior) / prior with positive prior base; previous_value/change/direction in export bundle Source: `MET-001/MET-002; backend/app/contracts/export_bundle.py`.
- **DERIVED-STANDALONE-QUARTER Standalone quarter derivation** (`implemented`): Cumulative minus compatible cumulative predecessor (Q2=H1-Q1, Q3=9M-H1), same company/currency/provider/concept/fiscal-year start, named in Evidence; otherwise withheld Source: `docs/04-specs/formulas.md RM-06`.
- **DERIVED-ANNUALIZATION Annualization** (`explicitly_not_done`): NOT performed: quarterly figures are quarter rates, never annualised and never trended against annual/cumulative figures Source: `docs/04-specs/formulas.md RM-06`.
- **DERIVED-PEER-STATS Peer median/range/difference-from-median** (`implemented`): Median and range only over eligible peers (min_peers in config/peers.yaml, never silently reduced); no ranking; monetary metrics in different currencies are not_comparable Source: `config/peers.yaml; backend/app/contracts/peers.py`.
- **DERIVED-FX FX conversion** (`explicitly_not_done_no_provider`): NOT performed: no FX rate is invented; cross-currency monetary comparison is not_comparable Source: `docs/04-specs/risk-rules.md RM-07 peers note`.
- **DERIVED-VALUATION-INPUTS EPS / book value per share / market cap / EV / EBITDA / DPS fallback** (`blocked_price_provider_tbd`): Derived inside MET-020..MET-023 as recorded per formula; raw close withheld, price provider TBD Source: `config/methodology_catalogue.yaml formulas MET-020..MET-023`.
- **DERIVED-SCORING Named-model scoring** (`implemented`): Piotroski 9 binary signals; Altman weighted Z with zones 1.81/2.99; no composite/company score, no ranking Source: `MET-024/MET-025`.
- **DERIVED-THRESHOLD-DISTANCE Distance to set limit** (`implemented`): Figure, configured limit, absolute gap, gap as percent of limit where meaningful, above/below/at; deterministic, no advice Source: `docs/04-specs/risk-rules.md; backend/tests/unit/m4_risk/test_threshold_distance.py`.
- **DERIVED-PRICE-ADJUSTMENT Price adjustment basis** (`implemented_provider_tbd`): Provider adjustment basis recorded per bar (unadjusted requested where supported); raw close never displayed/exported Source: `backend/app/contracts/canonical.py PriceAdjustment`.
- **DERIVED-MACRO-YOY Macro year-on-year change** (`implemented`): CPI YoY derived from published unadjusted index values in the BLS adapter; seasonally adjusted unemployment published directly Source: `backend/app/modules/m1_acquisition/adapters/bls_macro_source.py`.
- **DERIVED-SCENARIOS Scenarios / what-if** (`not_implemented_interface_only`): No scenario calculation found in backend modules or config at this commit; workspace scenario surfaces are interface definitions with honest not-available states Source: `frontend/src/features/shell/workspace/surfaces.ts (scenario-calculator/scenario-results)`.
- **DERIVED-RESTATEMENT Restatement handling** (`implemented`): Snapshots immutable; exported bundle carries snapshot inputs so a later restatement cannot change an exported figure Source: `backend/app/modules/m6_evidence/domain/export_bundle.py`.

## Inaccessible editions

A source whose exact edition/pages were not inspected from a lawfully accessible copy is recorded BLOCKED with edition/chapter/page/ISBN null. No page is invented, no lawful alternative is presented as that book, and no book/paper text is redistributed. Product/docs/thesis must use this same versioned record; thesis sync remains blocked on book access (Phase 12).
