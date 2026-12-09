# Spec: Financial analysis engine
Objective: O3   Module: M3   Status: draft

## Purpose
Calculate deterministic metrics and trends from validated data (FR-4).
Every formula comes only from `docs/04-specs/formulas.md` (26 formulas, 8 groups,
FR-21). No formula is implemented unless it is in the catalogue. The engine reads
only validated canonical rows (M2 `is_record_valid` / `list_valid_statement_ids`);
an invalid or unvalidated row is refused, never calculated from. A metric with a
missing input, or one that does not apply to the company type, returns
`not_applicable` / `insufficient_data` with a reason — never a guessed number.

## Requirements

- **M3-01 (FR-4, D0):** The engine implements all 26 catalogue formulas, grouped
  as the catalogue groups them (growth 2, profitability 6, liquidity 2, leverage 3,
  cash flow 3, efficiency 3, valuation 4, named models 3). Each formula is one pure
  function: validated canonical rows in, `Decimal` out, no I/O inside a formula.
- **M3-02 (FR-4):** Every formula result is a `MetricResult` (contract `1.0.0`):
  `computed` carries a `Decimal` value; `not_applicable` / `insufficient_data`
  carry `value=None` and a non-empty `reason`. Every result carries an `Evidence`
  record (source, filing/field, formula, inputs, version, result, output label
  `system_calculated` or `provider_retrieved` for the reported operating-cash-flow
  figure).
- **M3-03 (FR-4, D3):** "Not applicable" / "insufficient data" rules, per formula
  (see table below). A zero denominator returns `insufficient_data`
  ("denominator is zero"), never a guessed number and never an exception.
- **M3-04 (FR-4, D2):** Trends: every computed metric for a period that has a
  previous-period value of the same metric carries `previous_value`, `change`
  (`value - previous_value`) and `direction` (`up` / `down` / `flat`) on the
  `MetricResult` (new optional contract fields; see D2). A first period with no
  previous value has all three trend fields empty.
- **M3-05 (FR-4, D1, NFR-1):** Golden tests: at least 10 companies, each formula
  checked against a hand-calculated value from that company's official filing.
  Fixtures in `backend/tests/fixtures/` (inputs + expected, each value carrying its
  source: company, filing, field); tests in `backend/tests/golden/` with
  `@pytest.mark.golden`; tolerance written in each test. No golden test calls the
  internet or a real LLM.
- **M3-06 (FR-22, D5):** Public API: the engine is exposed only through
  `m3_analysis/api.py`, plus versioned HTTP endpoints under `/api/v1/analysis`.
  Results are persisted as `MetricResult` rows through the M3 repository; a metric
  is never edited after writing (Step 1 immutability guard) — a new run writes new
  rows under a new snapshot id.
- **M3-07 (FR-4):** Input resolution: statement item keys are the names in the
  table below. Interest-bearing debt is the `interest_bearing_debt` item when
  present, otherwise `long_term_debt + short_term_debt` when both are present,
  otherwise the debt metric is `insufficient_data`. Tax rate is the `tax_rate`
  item when present, otherwise `income_tax_expense / pre_tax_income` when both
  are present and `pre_tax_income` is not zero, otherwise ROIC is
  `insufficient_data`. Working capital is `current_assets - current_liabilities`.
  Share price is the latest stored `PriceBar` close on or before `period_end`
  for the company's instrument; no stored price bar means every valuation metric
  is `insufficient_data`. Dividend per share is the `dividends_per_share` item
  when present, otherwise `dividends_paid / shares_outstanding`.
- **M3-08:** Shares outstanding are the shares outstanding at period end as
  reported on the filing cover page (the same count is used for EPS, book value
  per share, enterprise value and dividend per share). `TODO(supervisor)`: confirm
  period-end shares (not weighted-average shares) is the right count.
- **M3-09:** Averages use this period and last period: average = (this + last) / 2
  (catalogue rule). A metric needing an average with no last period returns
  `insufficient_data`.
- **M3-10:** No LLM calls, no real price fetching, no Yahoo Finance anywhere in
  this step. Prices come only from stored `PriceBar` rows (fake adapter in M1,
  provider TBD).

## Formula table

Units: `ratio` for a plain ratio, `x` for a multiple/turnover/coverage,
`USD` for a money amount (in the filing's own currency units), `points` for
F-Score / Z-Score. Values are stored as decimals (0.111, not 11.1).

| ID | Name | Group | Formula | Inputs (item keys) | Unit | Not applicable | Insufficient data |
|---|---|---|---|---|---|---|---|
| MET-001 | Revenue growth | growth | (rev − rev_prev) / rev_prev | revenue (this + last) | ratio | — | either revenue missing; rev_prev = 0 |
| MET-002 | Net income growth | growth | (ni − ni_prev) / ni_prev | net_income (this + last) | ratio | — | either net income missing; ni_prev = 0 |
| MET-003 | Gross margin | profitability | gross_profit / revenue | gross_profit, revenue | ratio | — | either missing; revenue = 0 |
| MET-004 | Operating margin | profitability | operating_income / revenue | operating_income, revenue | ratio | — | either missing; revenue = 0 |
| MET-005 | Net margin | profitability | net_income / revenue | net_income, revenue | ratio | — | either missing; revenue = 0 |
| MET-006 | Return on equity (ROE) | profitability | net_income / avg equity | net_income, shareholders_equity (this + last) | ratio | — | any missing; avg equity = 0 |
| MET-007 | Return on assets (ROA) | profitability | net_income / avg total assets | net_income, total_assets (this + last) | ratio | — | any missing; avg assets = 0 |
| MET-008 | Return on invested capital (ROIC) | profitability | NOPAT / invested capital; NOPAT = operating_income × (1 − tax rate); invested capital = equity + interest-bearing debt | operating_income, tax rate (M3-07), shareholders_equity, interest-bearing debt (M3-07) | ratio | — | any missing; invested capital = 0 |
| MET-009 | Current ratio | liquidity | current_assets / current_liabilities | current_assets, current_liabilities | x | — | either missing; current_liabilities = 0 |
| MET-010 | Quick ratio | liquidity | (current_assets − inventory) / current_liabilities | current_assets, inventory, current_liabilities | x | no inventory reported in either period | other input missing; current_liabilities = 0 |
| MET-011 | Debt-to-equity | leverage | interest-bearing debt / equity | interest-bearing debt (M3-07), shareholders_equity | x | — | any missing; equity = 0 |
| MET-012 | Debt-to-assets | leverage | interest-bearing debt / total assets | interest-bearing debt (M3-07), total_assets | x | — | any missing; total_assets = 0 |
| MET-013 | Interest coverage | leverage | operating_income / interest_expense | operating_income, interest_expense | x | — | either missing; interest_expense = 0 |
| MET-014 | Operating cash flow | cash_flow | reported figure, taken from the cash flow statement | operating_cash_flow | USD | — | operating_cash_flow missing |
| MET-015 | Free cash flow (FCF) | cash_flow | operating_cash_flow − capital_expenditure | operating_cash_flow, capital_expenditure | USD | — | either missing |
| MET-016 | Free cash flow margin | cash_flow | FCF / revenue | FCF (MET-015), revenue | ratio | — | FCF or revenue missing; revenue = 0 |
| MET-017 | Asset turnover | efficiency | revenue / avg total assets | revenue, total_assets (this + last) | x | — | any missing; avg assets = 0 |
| MET-018 | Inventory turnover | efficiency | cost_of_goods_sold / avg inventory | cost_of_goods_sold, inventory (this + last) | x | no inventory reported in either period | other input missing; avg inventory = 0 |
| MET-019 | Receivables turnover | efficiency | revenue / avg trade receivables | revenue, trade_receivables (this + last) | x | no trade receivables reported in either period | other input missing; avg receivables = 0 |
| MET-020 | Price-to-earnings (P/E) | valuation | share_price / EPS; EPS = net_income / shares_outstanding | share_price (M3-07), net_income, shares_outstanding | x | — | any missing; EPS = 0 |
| MET-021 | Price-to-book (P/B) | valuation | share_price / BVPS; BVPS = equity / shares_outstanding | share_price (M3-07), shareholders_equity, shares_outstanding | x | — | any missing; BVPS = 0 |
| MET-022 | EV/EBITDA | valuation | EV / EBITDA; EV = share_price × shares + debt − cash; EBITDA = operating_income + depreciation_and_amortisation | share_price (M3-07), shares_outstanding, interest-bearing debt (M3-07), cash_and_equivalents, operating_income, depreciation_and_amortisation | x | — | any missing; EBITDA = 0 |
| MET-023 | Dividend yield | valuation | dividends_per_share / share_price | dividends_per_share (M3-07), share_price (M3-07) | ratio | — | any missing; share_price = 0 |
| MET-024 | Piotroski F-Score | named_models | sum of 9 signals (catalogue): ROA > 0; OCF > 0; ROA higher than last period; OCF > net income; long-term debt lower than last period; current ratio higher than last period; no new shares issued; gross margin higher than last period; asset turnover higher than last period | net_income, total_assets (3 periods for signal 3), operating_cash_flow, long_term_debt, current ratio, shares_outstanding, gross_profit, revenue | points | — | any signal unevaluable (missing input); needs 3 periods |
| MET-025 | Altman Z-Score | named_models | Z = 1.2·X1 + 1.4·X2 + 3.3·X3 + 0.6·X4 + 1.0·X5; X1 = working capital / total assets; X2 = retained_earnings / total assets; X3 = operating_income / total assets; X4 = market value of equity / total liabilities; X5 = revenue / total assets; total liabilities = total_assets − equity; market value of equity = share_price × shares_outstanding | working capital (M3-07), retained_earnings, operating_income, revenue, total_assets, shareholders_equity, share_price (M3-07), shares_outstanding | points | sector Financials (`config/metrics.yaml` exclude_sectors) | any missing; total_assets = 0 or total liabilities = 0 |
| MET-026 | Sloan accrual ratio | named_models | (net_income − operating_cash_flow) / avg total assets | net_income, operating_cash_flow, total_assets (this + last) | ratio | — | any missing; avg assets = 0 |

## Acceptance criteria

- **FR-4 / All formulas (M3-01, M3-02, M3-03):** GIVEN the 26-formula catalogue
  WHEN the engine runs THEN every formula produces `computed`,
  `not_applicable`, or `insufficient_data` — none is missing, none is guessed.
- **FR-4 / Golden (M3-05, NFR-1):** GIVEN at least 10 companies with
  hand-calculated golden values from official filings WHEN the engine calculates
  every formula THEN 100% of the reference cases pass within the tolerance
  written in each test.
- **Fail closed (M3-02, M3-03):** GIVEN a metric with missing input WHEN calculated
  THEN it returns `not_applicable` or `insufficient_data` with a reason, never a
  guessed number; GIVEN an invalid (unvalidated) row WHEN M3 is asked to use it
  THEN it is refused.
- **Trends (M3-04):** GIVEN two periods of a metric WHEN the trend is calculated
  THEN `change` and `direction` match hand calculation.
- **No invented data (M3-05, M3-10):** GIVEN the test suite WHEN inspected THEN
  every fixture is either clearly synthetic ("TEST") or a real filing value with
  its source recorded; no test calls the internet or a real LLM.
- **Quality bar:** `make check` exits 0 with zero warnings; backend pytest shows
  the new tests passing with the old tests still green; `gitleaks detect` clean;
  no banned wording ("US only" etc.) anywhere new; `docker compose up` result
  recorded (needs a machine with Docker — this VM has none).

## Decisions D0–D5 (proposed, recorded for the end of the project)

- **D0 — Formula set.** The 26 formulas in `docs/04-specs/formulas.md`, grouped as
  the catalogue groups them. No formula is implemented unless it is in the catalogue.
- **D1 — Golden-test companies.** 10 named companies from the proposed
  30-candidate list in `config/companies.yaml`: AAPL, MSFT, NVDA, GOOGL (Technology);
  JNJ (Health Care); JPM, BAC (Financials — tests `not_applicable` metrics);
  AMZN (Consumer Discretionary); CAT, GE (Industrials). The full 30-company /
  5-sector list stays `TODO(supervisor)` — the golden set does not need it.
- **D2 — Trend shape.** Each computed metric result carries `previous_value`,
  `change` and `direction` (`up` / `down` / `flat`) alongside the current value.
  Implemented as three new optional fields on the `MetricResult` contract
  (`previous_value`, `change`, `direction`), justified because a trend is part of
  a metric result, not a separate record: no side table, no new database column
  (trends are derived from the previous period's stored row at calculation time).
  Validator rule: trend fields are empty unless the result is `computed` with a
  previous value; when present, `change` must equal `value - previous_value`
  and `direction` must match the sign of `change`.
- **D3 — "Not applicable" rules.** Per the formula table above: sector exclusion
  from `config/metrics.yaml` (Altman Z-Score excludes Financials); inventory-based
  metrics (quick ratio, inventory turnover) and receivables turnover return
  `not_applicable` when the company reports no such item in either period;
  everything else missing returns `insufficient_data` with the reason.
- **D4 — Golden tolerances.** Written in each golden test. Defaults: ratios and
  multiples ±0.001, money amounts ±0.01 (in the fixture's currency units),
  Z-Score ±0.01, F-Score exact (integer 0–9). A formula needing a different
  tolerance states it in its test with the reason.
- **D5 — Metric persistence.** M3 writes `MetricResult` rows through its
  repository (the Step 1 table, immutability guard intact, Core-insert only);
  a metric is never recalculated in place — a new run writes new rows under a
  new snapshot id, which supersede the old ones.

## Inputs and outputs

Inputs: validated canonical records (M2) — `Company`, `FinancialStatement`,
`PriceBar` — obtained only through `m2_validation/api.py`
(`get_company`, `list_valid_statements`, `list_valid_price_bars`, added in this
step because M3 may import another module only through its `api.py`; the M3
repository uses SQLAlchemy Core reflection for writes, following the M1 pattern,
so it never imports the Step 1 ORM models).
Outputs: `MetricResult` rows with formulas, inputs and applicability, plus
`Evidence` records; HTTP responses under `/api/v1/analysis`.

## Out of scope
Risk rules (Step 6 / M4), peer engine (Step 7 / M5), report builder (Step 8 / M6),
verifier/assistant (Steps 9–10 / M7–M8), UI (Step 11 / M9), evaluation (Step 12 /
M10), LLM calls, price provider selection or fetching, changing validation rules
beyond Phase 0, real-company seed data beyond the golden-test fixtures.

## Open questions (`TODO(owner)` — decided at the end of the project)
1. M3-08: period-end shares outstanding vs weighted-average shares for EPS/BVPS.
2. D1: full 30-company / 5-sector list — `TODO(supervisor)`.
3. D4: confirm the default golden tolerances, or set different ones.
4. D2: confirm the three new optional `MetricResult` trend fields.
5. Price provider stays TBD (`TODO(supervisor)`); valuation metrics use stored
   price bars only until a provider is chosen.
