---
id: DOC-VALIDATION-SPEC
title: Canonical Data Validation Specification (M2)
version: 0.1
status: proposed
owner: TODO(supervisor)
last_updated: 2026-12-07
---

# Canonical Data Validation Specification (FR-3, O2)

> Living specification for Step 4 (`M2`). Source spec: `specs/m2-validation/spec-validation.md`.
> Validation never guesses or auto-repairs canonical values; it only inspects stored records and records flags + fail-closed validity statuses (`DataQualityReport`).

## 1. Three-Tier Validation Pipeline

1. **Tier 1 — Shape & Schema (`VAL-001`..`VAL-004`):** Verifies canonical contracts (`Company`, `FinancialStatement`, `PriceBar`, `Instrument`), strict `Decimal` (no `float` / `NaN` / `Infinity`), timezone-aware UTC `filed_at`, and `Market`/`Exchange`/`Instrument` foreign-key linkage.
2. **Tier 2 — Business Rules & Date Logic (`VAL-005`..`VAL-010`):** Verifies `PriceBar` non-negativity & `high >= low`, missing-dataset / core-input completeness, unsigned non-negative statement items (`revenue`, `cost_of_goods_sold`, asset/debt/cash/share counts), impossible/future dates (`filed_at < period_end`, future `period_end`/`filed_at`/`trade_date`), `400`-day staleness warning, and `filing_type` ↔ `period_type` agreement.
3. **Tier 3 — Cross-Field Consistency, Duplicates & Mis-Scaling (`VAL-011`..`VAL-015`):** Checks annual `period_end.month` vs `fiscal_year_end_month`, internal accounting subset & arithmetic checks (`current_assets <= total_assets`, `cash <= current_assets`, `inventory <= current_assets`, `gross_profit == revenue - cost_of_goods_sold`), OHLC envelope (`low <= open/close <= high`), instrument/market currencies, duplicate statements (`(company_id, period_end, filing_type)`) and duplicate price bars (`(instrument_id, trade_date)` / `(company_id, trade_date)`), and `>= 1,000x` mis-scaling discontinuities across comparable filings of the same company.

## 2. Fail-Closed Persistence & Boundaries
- Every validation run persists `ValidationRunRow` (`validation_runs`) and `RecordValidationStatusRow` (`record_validation_statuses`) via Alembic migration `0003_m2_validation_outcomes`.
- Canonical tables (`companies`, `instruments`, `financial_statements`, `price_bars`) are never modified.
- Downstream modules (`M3` metrics first) check `m2_validation.api.is_record_valid(...)` or `list_valid_statement_ids(...)`, refusing any unvalidated or invalid row (`False`).
- `m1_acquisition` remains decoupled below `m2_validation` (`feature-flow` `import-linter` rule).

## 3. Open Items (`TODO(supervisor)`)
- Near-zero denominator exclusion / materiality floor for `VAL-015` (`1,000x` scale check): provisional `Decimal("1000")` baseline floor in the pair branch (Step 5 Phase 0, G1) — a pair whose smaller magnitude is below the floor is not flagged; the >= 3-observation median branch is unchanged. Confirm the floor value or set a different number.
- Rounding tolerance policy (exact `0` vs XBRL rounding margin) for `VAL-012` `gross_profit == revenue - cost_of_goods_sold`: provisional `Decimal("1")` USD tolerance (Step 5 Phase 0, G2). Confirm the tolerance or set a different number.
- Confirmation of `400`-day staleness (`VAL-009`) and `52/53`-week fiscal year-end handling (`VAL-011`).
