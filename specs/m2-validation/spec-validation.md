# Spec: Canonical Data Validation Engine (Step 4 — M2)
Objective: O2 (100% seeded invalid detection)   Module: M2 (`m2_validation`)   Status: proposed (awaiting Gate 0 approval)

> Note: Step 1 contracts and ORM models are documented in `specs/m2-validation/spec.md` (do not overwrite). This spec covers Step 4 (`FR-3` validation engine, `FR-22` validation API, and `O2` seeded-invalid detection).

## Purpose
Validate every canonical record (`Company`, `Instrument`, `FinancialStatement`, `PriceBar`) stored in Step 1 tables for schema shape, value/date bounds, completeness, internal consistency, duplicates, and mis-scaling — emitting a standard `DataQualityReport` (`QualityFlag` list) and persisting fail-closed per-record validation statuses so downstream modules (`M3` metrics, `M4` risk, `M5` peers, `M6` reports) never consume unvalidated or invalid data (`FR-3`, `O2`). Validation flags and rejects invalid rows; it never modifies or guesses canonical values.

## Sources & Conflicts Found at Baseline
- `docs/01-requirements/srs.md` (`FR-3`, `O2`, `FR-22`), Step 1 contracts (`backend/app/contracts/canonical.py`), Step 1 ORM tables (`backend/app/modules/m2_validation/models/`), and Step 3 flags (`backend/app/modules/m1_acquisition/domain/data_quality.py`).
- **Conflict 1 (Architecture / Phase 3):** `backend/pyproject.toml` `feature-flow` (`import-linter`) layers `app.modules.m2_validation` **above** `app.modules.m1_acquisition` (matching `m1 -> m2` pipeline order). Therefore, `m1_acquisition` **cannot** import `m2_validation.api` without breaking `lint-imports`. Proposed resolution: keep `m1_acquisition` free of `m2_validation` imports; `m2_validation` validates persisted canonical rows written by M1 (via `m2_validation/api.py` and `/api/v1/validation/*`), and higher layers (`M3` / pipeline callers) invoke `M2` or require `is_record_valid(...)`.
- **Conflict 2 (`PENDING-DECISIONS.md`):** `~/workspace/your_files/fyp-handover/PENDING-DECISIONS.md` does not exist on this Mac; A1–A3 context is taken verbatim from Step 1 docs and the Step 4 brief.

## Scope

### In scope
1. **3-tier deterministic validation engine (`backend/app/modules/m2_validation/domain/`):**
   - Tier 1 — Shape & Schema (`VAL-001`..`VAL-004`)
   - Tier 2 — Business Rules & Value/Date Logic (`VAL-005`..`VAL-010`)
   - Tier 3 — Cross-Field Consistency, Duplicates & Mis-Scaling (`VAL-011`..`VAL-015`)
2. **Validation outcome persistence (`D1`):** New Alembic migration `0003_m2_validation_outcomes` adding `validation_runs` and `record_validation_statuses` (preserving immutable canonical rows).
3. **Public Python facade & versioned HTTP API (`D2`, `FR-22`):** `m2_validation/api.py` and `/api/v1/validation/*` endpoints returning `DataQualityReport` and standard bilingual `ErrorResponse`.
4. **Tests:** Per-rule unit tests, a clearly synthetic (`TEST`) seeded-invalid test suite achieving **100% detection**, end-to-end DB/API integration tests, and regression passes (`M11`, `M1`).
5. **Documentation (`Phase 5`):** `docs/04-specs/validation.md`, `docs/03-design/api.md`, `docs/03-design/database.md`, `docs/01-requirements/rtm.md`, `STATUS.md`, `CHANGELOG.md`.

### Out of scope
- Modifying `0001_m11_accounts` or `0002_m2_canonical_model`, changing Step 1 Pydantic contracts, changing M1 EDGAR ingestion code, metric formulas (Step 5 / M3), risk rules (Step 6 / M4), peer comparison (Step 7 / M5), reports/UI, real-company seed data, or LLM calls.

## Decisions Proposed for Gate 0 Approval (D0–D4)

### D0 — Validation Rule Catalogue (3 Tiers, 15 Rules: `VAL-001`..`VAL-015`)
Every rule is implemented as its own focused function in `m2_validation/domain/`. The engine runs Tiers 1 → 2 → 3 in order, collects `QualityFlag` records into `DataQualityReport`, and **never** edits or auto-repairs source rows.

| ID | Tier | Scope | Check Summary | `QualityFlag.code` | Severity |
| --- | --- | --- | --- | --- | --- |
| `VAL-001` | 1 (Shape) | Company | Validates `Company` shape (`company_id`, `name`, `sector`, `market_code`, `fiscal_year_end_month` `1..12`, `external_ids`) against contract. | `INVALID_COMPANY_SHAPE` | `error` |
| `VAL-002` | 1 (Shape) | Statement | Validates `FinancialStatement` shape (`filing_type`, `period_type`, 3-char `currency`, non-empty `provider`/`filing_reference`, UTC `filed_at`, `StrictDecimal` `items`). | `INVALID_STATEMENT_SHAPE` | `error` |
| `VAL-003` | 1 (Shape) | PriceBar | Validates `PriceBar` shape (`instrument_id`, `company_id`, `trade_date`, 3-char `currency`, `StrictDecimal` OHLC, `int` volume, non-empty `provider`). | `INVALID_PRICE_BAR_SHAPE` | `error` |
| `VAL-004` | 1 (Shape) | Linkage | Verifies company references an existing `Market`, instruments reference valid `Company` + `Exchange` in that market, and price bars reference valid company/instrument. | `ORPHAN_CANONICAL_LINK` | `error` |
| `VAL-005` | 2 (Business) | PriceBar | Reuses `PriceBar.validate_price_bounds`: `open/high/low/close >= 0`, `high >= low`, `volume >= 0`. | `INVALID_PRICE_BOUNDS` | `error` |
| `VAL-006` | 2 (Business) | Company Dataset | Reuses Step 3 completeness rules: flags empty statements (`MISSING_STATEMENTS`, `error`), empty price bars (`MISSING_PRICE_DATA`, `warning`), and absent core line items on latest periodic filing (`MISSING_STATEMENT_INPUT`, `warning`). | `MISSING_STATEMENTS` / `MISSING_PRICE_DATA` / `MISSING_STATEMENT_INPUT` | `error` / `warning` |
| `VAL-007` | 2 (Business) | Statement | Rejects negative values on unsigned line items (`revenue`, `cost_of_goods_sold`, `total_assets`, `current_assets`, `current_liabilities`, `inventory`, `trade_receivables`, `long_term_debt`, `cash_and_equivalents`, `shares_outstanding`, `dividends_per_share`). | `NEGATIVE_UNSIGNED_LINE_ITEM` | `error` |
| `VAL-008` | 2 (Business) | Dates | Flags future dates (`period_end`, `filed_at.date()`, `trade_date` > `reference_date`) and filings dated before period end (`filed_at.date() < period_end`). | `FUTURE_PERIOD_DATE` / `FUTURE_FILING_DATE` / `FUTURE_PRICE_DATE` / `FILING_BEFORE_PERIOD_END` | `error` |
| `VAL-009` | 2 (Business) | Filing Age | Reuses Step 3 rule: flags when latest periodic filing `period_end` exceeds `stale_annual_days` (`400` days default). | `STALE_FILING` | `warning` |
| `VAL-010` | 2 (Business) | Statement | Verifies `filing_type` ↔ `period_type` agreement (`10-K`/`annual` → `annual`; `10-Q`/`quarterly` → `quarterly`). | `FILING_PERIOD_TYPE_MISMATCH` | `error` |
| `VAL-011` | 3 (Cross-Field) | Company ↔ Statement | Reuses Step 3 check: flags when annual `period_end.month` differs from `Company.fiscal_year_end_month` (`52/53`-week calendars reviewed in `TODO(owner)`). | `FISCAL_YEAR_END_MISMATCH` | `warning` |
| `VAL-012` | 3 (Cross-Field) | Statement Internal | When both participating line items exist, verifies structural accounting inequalities (`current_assets <= total_assets`, `cash_and_equivalents <= current_assets`, `inventory <= current_assets`) and `gross_profit == revenue - cost_of_goods_sold` consistency within a provisional `Decimal("1")` USD rounding tolerance (Step 5 Phase 0, G2, `TODO(supervisor)`). | `STATEMENT_TOTAL_INCONSISTENCY` | `error` |
| `VAL-013` | 3 (Cross-Field) | Currency & OHLC Envelope | Verifies OHLC envelope (`low <= open <= high` and `low <= close <= high` → `OHLC_ENVELOPE_VIOLATION`, `error`); `PriceBar.currency == Instrument.currency` (`PRICE_CURRENCY_MISMATCH`, `error`); and `FinancialStatement.currency == Market.currency` (`STATEMENT_CURRENCY_MISMATCH`, `warning`). | `OHLC_ENVELOPE_VIOLATION` / `PRICE_CURRENCY_MISMATCH` / `STATEMENT_CURRENCY_MISMATCH` | `error` / `warning` |
| `VAL-014` | 3 (Duplicates — D3) | Statements & PriceBars | Detects duplicate records across providers or batches (see D3). First copy stays valid; duplicates fail. | `DUPLICATE_STATEMENT` / `DUPLICATE_PRICE_BAR` | `error` |
| `VAL-015` | 3 (Mis-Scaling — D4) | Multi-Filing Scale | Detects order-of-magnitude (`>= 1000x`) unit/scale jumps across comparable filings of the same company (see D4). | `SUSPECTED_SCALE_ERROR` | `error` |

### D1 — Where Validation Outcomes Live
- Create a new Alembic migration **`0003_m2_validation_outcomes`** (extending `0002_m2_canonical_model`, reversible via `downgrade()`, never editing `0001` or `0002`) with two tables:
  1. `validation_runs`: `id` (PK), `company_id` (`FK companies.id` CASCADE), `passed` (`Boolean`), `flags_count` (`Integer`), `report_json` (`JSON`), `validated_at` (`DateTime(timezone=True)` UTC).
  2. `record_validation_statuses`: `id` (PK), `run_id` (`FK validation_runs.id` CASCADE), `company_id` (`FK companies.id` CASCADE), `record_type` (`"company" | "statement" | "price_bar"`), `record_id` (`String(160)`), `is_valid` (`Boolean`), `flags_json` (`JSON`), `validated_at` (`DateTime(timezone=True)` UTC), with unique constraint `(record_type, record_id)` updated deterministically on each run so downstream modules (`M3`+) can query the current fail-closed status (`is_valid == True`) of any row without mutating immutable canonical tables (`financial_statements`, `price_bars`).

### D2 — Public API & HTTP Endpoints (`m2_validation/api.py`, `/api/v1/validation/*`)
- Python facade exports on `backend/app/modules/m2_validation/api.py`:
  - Existing Step 1 exports: `ImmutabilityError`, `MarketDataSource`
  - New validation functions:
    - `validate_company(db: Session, company_id: str, *, reference_date: date | None = None, persist: bool = True) -> DataQualityReport`
    - `validate_statement(statement: FinancialStatement, *, company: Company | None = None, market_currency: str | None = None, reference_date: date | None = None) -> DataQualityReport`
    - `validate_price_bar(price_bar: PriceBar, *, instrument: Instrument | None = None, reference_date: date | None = None) -> DataQualityReport`
    - `validate_all(db: Session, *, reference_date: date | None = None, persist: bool = True) -> list[DataQualityReport]`
    - `is_record_valid(db: Session, record_type: str, record_id: str) -> bool`
- HTTP routes mounted under `/api/v1/validation` in `backend/app/main.py`:
  - `POST /api/v1/validation/companies/{company_id}` → validates stored company data, persists D1 status, returns `DataQualityReport` (`404` standard bilingual `ErrorResponse` if company missing).
  - `POST /api/v1/validation/all` → validates all stored companies, returns `ValidationBatchResponse` (`reports: list[DataQualityReport]`).
  - `GET /api/v1/validation/companies/{company_id}/report` → returns the latest persisted `DataQualityReport` (`404` if not yet validated).

### D3 — Duplicate Detection Keys
- Canonical DB unique constraints enforce `(company_id, filing_type, period_end, provider)` on `financial_statements` and `(instrument_id, trade_date, provider)` on `price_bars`. Duplicates can therefore still enter across different providers (or within an un-deduplicated record list):
  - **Statement duplicate key:** `(company_id, period_end, filing_type)`
  - **Price-bar duplicate key:** `(instrument_id, trade_date)` (and cross-instrument conflict `(company_id, trade_date)` for the same `company_id`).
- Retention order: records are ordered deterministically (`filed_at` / `created_at` / `id` or list order); the **first** copy stays valid and every subsequent duplicate copy raises `DUPLICATE_STATEMENT` or `DUPLICATE_PRICE_BAR` (`severity="error"`).

### D4 — Mis-Scaling Detection Rule
- SEC EDGAR `companyfacts` reports values in raw `USD` (full units), `shares`, `USD/shares`, or `pure`. Mis-scaled data (e.g. a `$K` thousands or `$M` millions filing entered without scaling) introduces factor-of-`1,000` (`10^3`) or `1,000,000` (`10^6`) errors.
- Rule (`VAL-015`):
  - Group a company's statements by comparable `period_type` (`annual` compared only against `annual`; `quarterly` compared only against `quarterly`). Point-in-time balance-sheet stock items (`total_assets`, `current_assets`, `current_liabilities`, `cash_and_equivalents`, `shareholders_equity`, `long_term_debt`, `shares_outstanding`) are additionally comparable across `annual` and `quarterly` filings of the same company.
  - For each non-zero line item with `>= 2` comparable observations, compute the baseline median magnitude (`median(|vals|)` when `>= 3` observations exist; or compare pairs when `2` observations exist) and flag any observation whose magnitude ratio (`max / min` against the baseline) is `>= Decimal("1000")` (exact thousands-to-USD unit factor) as `SUSPECTED_SCALE_ERROR` (`severity="error"`).
  - Limits (documented explicitly): (a) cannot trigger when a company has only 1 filing and no cross-period comparable values; (b) genuine multi-order-of-magnitude swings near zero earnings (e.g. break-even `$1` vs `$5,000`) are sensitive without a minimum materiality floor.

## Acceptance Criteria (GIVEN / WHEN / THEN)

- **FR-3 / Seeded Invalid Detection (`O2`):**
  - GIVEN a clearly synthetic (`TEST`) seeded set of invalid records covering bad shape/type, negative unsigned values, future dates, filing-before-period-end dates, OHLC envelope errors, and internal statement inconsistencies WHEN the validation engine runs THEN **100%** of seeded invalid records raise `error` `QualityFlag`s naming each record and rule code, and `passed == False`.
- **FR-3 / Duplicate Detection (`D3`):**
  - GIVEN two statements for the same `(company_id, period_end, filing_type)` (e.g. from two providers) or two price bars for `(company_id, trade_date)` WHEN validated THEN the first copy stays valid and the second copy is flagged `DUPLICATE_STATEMENT` / `DUPLICATE_PRICE_BAR`.
- **FR-3 / Mis-Scaling Detection (`D4`):**
  - GIVEN a synthetic company's comparable filings where one statement has amounts scaled off by `1,000x` WHEN validated THEN `SUSPECTED_SCALE_ERROR` flags that statement; GIVEN normally growing synthetic filings (`< 1,000x` ratio) THEN `VAL-015` passes with zero flags.
- **FR-3 / Valid Data Untouched:**
  - GIVEN valid synthetic `Company`, `Instrument`, `FinancialStatement`, and `PriceBar` rows WHEN validated THEN `DataQualityReport.passed == True` (`error` flag count `0`) and source rows remain byte-for-byte unchanged in DB.
- **Fail-Closed Gate (`D1`):**
  - GIVEN a persisted invalid statement or price bar WHEN `is_record_valid(db, record_type, record_id)` is called THEN it returns `False` (and returns `False` for unvalidated records).
- **FR-22 / Public API & Quality:**
  - GIVEN `/api/v1/validation/*` routes mounted in `main.py` WHEN `make check` runs THEN `lint-imports` keeps all 3 contracts (`m2 -> m1` obeyed, M1 does not import M2), `mypy --strict` passes, `ruff` passes, `pytest` passes with 0 warnings, and `gitleaks detect` is clean.

## Open Questions (`TODO(owner)` — Confirm at Gate 0)
1. **Architecture conflict confirmation:** Confirm keeping M1 independent of M2 imports (`m2 -> m1` per `backend/pyproject.toml` `import-linter`) rather than having M1 call `m2_validation/api.py` directly (which breaks `feature-flow`).
2. **D4 near-zero line items:** Provisional `Decimal("1000")` baseline floor in the pair branch (Step 5 Phase 0, G1, `TODO(supervisor)`): a two-observation pair whose smaller magnitude is below the floor is not flagged. Confirm the floor value or set a different number.
3. **`VAL-012` gross profit exactness vs rounding:** Provisional `Decimal("1")` USD tolerance (Step 5 Phase 0, G2, `TODO(supervisor)`). Confirm the tolerance or set a different number.
4. **52/53-week fiscal calendars (`VAL-011`) & `400`-day staleness (`VAL-009`):** Confirm keeping `FISCAL_YEAR_END_MISMATCH` and `STALE_FILING` (`400` days) as `warning` (non-blocking) for now.
5. **`Validation` error classification in `standard_error_for_code`:** Confirm HTTP `404` / `422` bilingual codes in `backend/app/core/errors.py` are sufficient for missing companies/unvalidated reports.
