# 03 — Architecture Audit

## Diagrams
- Module dependency diagram: [module_dependency_diagram.mmd](file:///Users/canopus/FYP/siftly/docs/audit/module_dependency_diagram.mmd)
- End-to-end data-flow diagram: [data_flow_diagram.mmd](file:///Users/canopus/FYP/siftly/docs/audit/data_flow_diagram.mmd)
- Database ER diagram: [database_er_diagram.mmd](file:///Users/canopus/FYP/siftly/docs/audit/database_er_diagram.mmd)

## Strengths (Verified)
- **Strict modular monolith enforced automatically:** `lint-imports` analyzed **239 files / 657 dependencies** — **3 kept, 0 broken** (`feature-flow`, `m4-m5-independence`, `m11-never-imports-feature-modules`). AST check across `core`, `contracts`, and `m1–m4` found **0 cross-module internal imports** and **0 backward imports**.
- **Contract boundary discipline:** 12 strict frozen Pydantic v2 contracts in `backend/app/contracts/` reject floats in `StrictDecimal`, reject naive datetimes in `UtcDatetime`, and withhold `share_price` in `Evidence` and `EvidenceBundle`.
- **Clean fault isolation:** M1 price/macro failures return typed unavailable states; M7 LLM failures fall back to deterministic verified templates; M1–M8 routers isolate errors into bilingual `ErrorResponse`.
- **Consistent vertical slice pattern:** Every backend module follows `api.py`, `router.py`, `schemas.py`, `models.py`, `repository.py`, `domain/`, `adapters/`.

## Architectural Issues Found
1. **Hardcoded domain rules/thresholds violating Rule 10 (`AUD-029`):** `MIN_PEERS=3` (`m5/comparison.py:18`), `DEFAULT_STALE_ANNUAL_DAYS=400` (`m1/data_quality.py:22`), `SCALE_FACTOR_THRESHOLD=1000` / `VAL_015_BASELINE_FLOOR=1000` / `VAL_012_ROUNDING_TOLERANCE_USD=1` (`m2/rules_consistency.py:16,22,26`), `FORMULA_VERSION="1.0.0"` vs `config/metrics.yaml` `"0.1.0"`, hardcoded `METRIC_UNITS`/`FORMULA_TEXT` (`m3/registry.py`), hardcoded M4 rule names (`rule_001..008*.py`).
2. **Market-independence leaks (`AUD-020`, `AUD-029`, `AUD-031`):** `frontend/src/api/client.ts:401` hardcodes `market_code: "US"`; `m8_assistant/domain/premise.py:293-301` hardcodes `"USD"`; `VAL-012` tolerance is USD-specific; M5 peers lack currency/unit checks (`AUD-021`).
3. **Duplicated logic across backend & clients:**
   - `_consecutive_declines` duplicated in `rule_005_margin_pressure.py:27-42` and `threshold_distance.py:100-116` (sharing the same gap-year bug).
   - Rate-limiter cache/lock pattern duplicated between `m1_acquisition/api.py:293-318` and `core/security.py:201-235`.
   - Four separate permanent `_TABLE_CACHE` dicts across `m1..m4/repository.py` never invalidate on live DDL (`AUD-040`).
   - `rule_val_005_price_bounds` duplicates `rule_val_003_price_bar_shape`.
   - `edgar_parser.py` and `filing_events.py` independently parse `filings.recent` with inconsistent strictness.
   - Web & mobile duplicate `tokens.ts` (already drifted: mobile lacks `dangerBg`/`dangerText`), `requestJson`/`ApiError`, and number/metric formatters (`formatFigure.ts` 554L vs `formatNumber.ts`/`metricGuide.ts`/`plainText.ts`).
4. **In-process state limits horizontal scaling (`AUD-035`):** All rate limiters (`SlidingWindowRateLimiter`), provider daily quotas (`ProviderHttpClient`), macro cache (`MacroService`), directory cache (24h `WeakKeyDictionary`), and LLM circuit breakers are process-local. Multi-worker deployments lose coordination and reset quotas on restart.
5. **Transaction & read-consistency boundaries:** `ingest_company()` commits before `evaluate_ingestion_quality()` (`acquisition_service.py:614`); `save_validation_outcome()` computes `max(validated_at)+1us` without a lock (`m2/repository.py:378`); M3/M4/M5 share `analysis_snapshots` via EXISTS filters; M6 `export_report_bundle` joins live M2 statements (`AUD-023`).
6. **Can this architecture support the approved master scope?** **Yes — modular monolith stays sound.** Adding PSX (`FR-29`) requires a `PsxDataSource` adapter + exchange/sector/currency config (no rewrite of M3–M7 once `AUD-006`, `AUD-020`, `AUD-021`, `AUD-029`, `AUD-031` are fixed). `FR-25`–`FR-28` fit cleanly as new vertical slices (`m12_events`, `m13_exposure`, `m14_scenarios`, `m15_research` or inside existing slices) with `RS-1` isolated in its own experiment package. Do **not** split into microservices.
