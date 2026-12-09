---
id: DOC-METRICS-SPEC
title: Financial Analysis Engine Specification (M3)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-09
---

# Financial Analysis Engine Specification (FR-4, O3)

> Living specification for Step 5 (`M3`). Source spec: `specs/m3-analysis/spec.md`.
> Formula source: `docs/04-specs/formulas.md` (26 formulas, 8 groups) — the only
> formula source. No formula is implemented unless it is in the catalogue.

## 1. Formula set (D0)

All 26 catalogue formulas, grouped as the catalogue groups them: growth 2,
profitability 6, liquidity 2, leverage 3, cash flow 3, efficiency 3, valuation 4,
named models 3. Each formula is one pure function (validated canonical rows in,
`Decimal` out, no I/O inside a formula), one file per group under
`backend/app/modules/m3_analysis/domain/` (`growth.py`, `profitability.py`,
`liquidity.py`, `leverage.py`, `cash_flow.py`, `efficiency.py`, `valuation.py`,
`named_models.py`). The registry (`domain/registry.py`) loads `config/metrics.yaml`
as the single source of truth for names, groups and sector exclusions, and raises
if the YAML and the formula functions disagree. Only MET-025 (Altman Z-Score)
excludes a sector (Financials).

## 2. Validated-only input gate

The engine reads only validated canonical rows, through the read-only additions
to `m2_validation/api.py` (`get_company`, `list_valid_statements`,
`list_valid_price_bars`). An invalid or unvalidated row is refused, never
calculated from. One failed formula never aborts a run: the engine catches
`MetricUnavailable` per formula and records that metric as unavailable with a
reason. Only same-`period_type` consecutive periods are compared (annual vs
quarterly are never mixed).

## 3. Fail-closed results

Every result is a `MetricResult` (contract `1.0.0`): `computed` carries a `Decimal`
value; `not_applicable` / `insufficient_data` carry `value=None` and a non-empty
`reason`. A zero denominator returns `insufficient_data` ("denominator is zero"),
never a guessed number and never an exception. A missing input returns
`insufficient_data`; a metric that does not apply returns `not_applicable`
(Altman for Financials; quick ratio / inventory turnover / receivables turnover
when the company reports no such item in either period). Every result carries an
`Evidence` record (source, filing/field, formula, inputs, version, result,
output label `system_calculated`, except MET-014 operating cash flow, which is
the reported figure and carries `provider_retrieved`). Values are stored as
decimals (0.111, not 11.1); units are `ratio` / `x` / `USD` / `points`.

## 4. Input resolution (M3-07)

- Interest-bearing debt: the `interest_bearing_debt` item when present, else
  `long_term_debt + short_term_debt` when both are present, else the debt metric
  is `insufficient_data`.
- Tax rate: the `tax_rate` item when present, else
  `income_tax_expense / pre_tax_income` (pre-tax income not zero), else ROIC is
  `insufficient_data`.
- Working capital: `current_assets - current_liabilities`.
- Share price: the latest stored `PriceBar` close on or before `period_end`; no
  stored bar means every valuation metric is `insufficient_data`. Prices come only
  from stored rows (fake adapter in M1, provider TBD) — no real price fetching.
- Dividend per share: the `dividends_per_share` item when present, else
  `dividends_paid / shares_outstanding`.
- Shares outstanding: the shares outstanding at period end as reported on the
  filing cover page; the same count is used for EPS, book value per share,
  enterprise value and dividend per share (`TODO(supervisor)`, see §9).
- Averages: (this period + last period) / 2. A metric needing an average with no
  last period returns `insufficient_data`. Piotroski needs 3 periods.
- ROIC uses current-period equity + interest-bearing debt (not averaged).
- Altman total liabilities are computed as `total_assets - equity`, not read
  from the `total_liabilities` item.

## 5. Trends (D2)

Every computed metric for a period that has a previous-period value of the same
metric carries `previous_value`, `change` (`value - previous_value`) and
`direction` (`up` / `down` / `flat`) as optional fields on the `MetricResult`
contract, with a validator (trend fields empty unless `computed` with a previous
value; `change` must equal `value - previous_value`; `direction` must match the
sign of `change`). A first period with no previous value has all three trend
fields empty. Trends are derived from the previous period's stored row and are
not stored as separate columns; the repository re-derives them on read-back.

## 6. Persistence (D5)

A run writes one new `MetricResult` row per metric per period under a new
snapshot id (`analysis_snapshots` / `metric_results` / `evidence_records`,
Core-reflection inserts in `m3_analysis/repository.py`). A metric is never
edited after writing (Step 1 immutability guard) — a new run writes new rows.
M3 owns no tables of its own; it writes into the canonical analysis tables
created by migration 0002.

## 7. Golden tests (D1, D4)

10 companies, each formula checked against a hand-calculated value from that
company's official 10-K filing: AAPL, MSFT, NVDA, GOOGL (Technology); JNJ
(Health Care); JPM, BAC (Financials); AMZN (Consumer Discretionary); CAT, GE
(Industrials). Fixtures in `backend/tests/fixtures/m3_golden/` (inputs +
expected, every value carrying its source: company, filing, field); tests in
`backend/tests/golden/test_m3_golden.py` with `@pytest.mark.golden`, run with
`make test-golden`. Expected values are hand-calculated with independent
arithmetic (`backend/tests/golden/m3_golden_calc.py`, Decimal, from `docs/04-specs/formulas.md`),
never from the engine code. Tolerances are written in each test: ratios /
multiples ±0.001, money ±0.01, Z-Score ±0.01, F-Score exact. A coverage test
requires every formula to have at least one computed golden case across the set.
No golden test calls the internet or a real LLM. Per-company fixture-mapping
choices (store as reported, disclose, never derive or guess) are recorded in
each fixture's `notes` and in section D of the handover decisions list.

## 8. Public API (M3-06)

The engine is exposed only through `m3_analysis/api.py`, plus versioned HTTP
endpoints under `/api/v1/analysis` (see `docs/03-design/api.md`):

- `POST /api/v1/analysis/companies/{company_id}` (201) — calculate and persist
  metrics for a company, returns `MetricCalculationResponse` (`snapshot_id`,
  `company_id`, `results`).
- `GET /api/v1/analysis/companies/{company_id}` — latest persisted metrics.
- `GET /api/v1/analysis/companies/{company_id}/metrics/{metric_id}` — latest
  persisted value of one metric.

OpenAPI and shared TypeScript types are regenerated with `make openapi types`
after endpoint changes, never edited by hand.

## 9. Open items (`TODO(supervisor)`)

- Shares outstanding: period-end count (as built) vs weighted-average shares
  (M3-08).
- Golden tolerances: the D4 defaults as built (ratios/multiples ±0.001, money
  ±0.01, Z-Score ±0.01, F-Score exact) — confirm or set different numbers.
- Full 30-company / 5-sector candidate list (B5): the 10 golden companies are
  from the proposed list; the full list stays `TODO(supervisor)`.
- Fixture-mapping decisions (a)–(aa) in section D of the handover decisions
  list: per-company mapping choices (e.g. no gross profit line → not stored;
  bank items; NVDA split-adjusted prices; GE Vernova scope break).
- Apple interest expense: no interest expense is reported in Apple's 10-K, so
  MET-013 is `insufficient_data` for AAPL; "Cash paid for interest" is a cash
  figure and is not used.
- Item-key vocabulary gap: M1's XBRL map uses `capex` and
  `depreciation_amortization`; M3 reads `capital_expenditure` and
  `depreciation_and_amortisation`. Which vocabulary wins, or a mapping layer?
