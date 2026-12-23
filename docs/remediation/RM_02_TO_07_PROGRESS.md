# RM-02 to RM-07 remediation progress

Starting revision: `e32e7b5`. Existing RM-01 and other user work is uncommitted and preserved.

## Issue coverage matrix

| Milestone | Issue | Severity | Original finding | Requirement | Affected file | Acceptance criteria | Status | Evidence |
|---|---|---|---|---|---|---|---|---|
| RM-02 | AUD-005 | P1 | run_deterministic.py ignores --out and hits live .env LLM keys | NFR-3 | docs/benchmark/run_deterministic.py | Script disables external LLM keys by default, honors --out, and records actual mode per row. | in progress | pending |
| RM-02 | AUD-041 | P2 | score_answers.py double-count false positive & widespread documentation drift | FR-21.6 | docs/benchmark/score_answers.py | Fix scorer deduplication and sync living docs to HEAD. | in progress | pending |
| RM-02 | AUD-049 | P3 | 4 pytest DeprecationWarnings in test_w4_backend_security.py | NFR-7 | backend/tests/security/test_w4_backend_security.py | Set cookies on client instance to restore zero warnings. | in progress | pending |
| RM-03 | AUD-002 | P1 | Daily LLM quota bypassed for all M8 assistant calls | NFR-9, FR-11 | backend/app/modules/m7_explain_verify/api.py | All default-adapter LLM calls pass through _llm_quota.try_acquire(). | pending targeted reproduction | pending |
| RM-03 | AUD-003 | P1 | False-premise corrections and missing-metric notes silently dropped on LLM response | FR-11, FR-12 | backend/app/modules/m8_assistant/api.py | Premise corrections and missing-metric notes persist in both llm_verified and deterministic_fallback modes. | pending targeted reproduction | pending |
| RM-03 | AUD-004 | P1 | query_guard only runs on unmatched intent; non-stock queries bypass or dump summary | FR-13 | backend/app/modules/m8_assistant/api.py | Non-stock/personal guard runs before financial intent routing and failed LLM unmatched calls return unmatched_text. | pending targeted reproduction | pending |
| RM-03 | AUD-030 | P2 | _answer_line_items bypasses LLM; _verify omits periods; result_period_types breaks on *_source keys | FR-11, FR-12 | backend/app/modules/m8_assistant/api.py | Strip *_source keys in _items_match, pass periods to verify_statements, align line_item path. | pending targeted reproduction | pending |
| RM-04 | AUD-008 | P1 | metric_results lacks period_type column; DB reload mixes annual and quarterly trends | FR-4 | backend/alembic/versions/0002_m2_canonical_model.py | Migration adds period_type and trend reads stay strictly within matching period_type. | pending targeted reproduction | pending |
| RM-04 | AUD-012 | P1 | evidence_records column widths smaller than Evidence contract max_length | FR-9 | backend/alembic/versions/0002_m2_canonical_model.py | Migration widens columns to match contract bounds with Postgres round-trip test. | pending targeted reproduction | pending |
| RM-04 | AUD-024 | P2 | Immutability is ORM-only (no DB triggers, no before_delete); M1 overwrites statements in place | FR-9 | backend/app/modules/m1_acquisition/repository.py | Restatements create versioned rows; immutable tables protected by Postgres triggers/privileges. | pending targeted reproduction | pending |
| RM-04 | AUD-025 | P2 | Database uniqueness/FK/precision gaps in 0002_m2_canonical_model | FR-3, FR-9 | backend/alembic/versions/0002_m2_canonical_model.py | Alembic migration adds constraints/FK/composite index and documents/widens precision. | pending targeted reproduction | pending |
| RM-04 | AUD-040 | P2 | Permanent table caches, unverified BEA tables, UNSIGNED_LINE_ITEMS gaps, Piotroski 5/7 simplifications | FR-2, FR-3, FR-4 | backend/app/modules/m3_analysis/domain/named_models.py | Document/resolve each during Stage 3-5 backend hardening. | pending targeted reproduction | pending |
| RM-05 | AUD-013 | P1 | MacroService 300s negative cache can exhaust BLS 25/day quota in ~2h | FR-24.3 | backend/app/modules/m1_acquisition/domain/macro_service.py | Non-transient upstream states cache for full positive TTL or separate long TTL. | pending targeted reproduction | pending |
| RM-05 | AUD-014 | P1 | DUPLICATE_PRICE_BAR ignores provider/instrument; VAL-015 flags legitimate near-breakeven swings | FR-3 | backend/app/modules/m2_validation/domain/rules_consistency.py | Deduplicate per (instrument_id, trade_date, provider) using precedence; scope VAL-015 safely. | pending targeted reproduction | pending |
| RM-05 | AUD-026 | P2 | SEC EDGAR client uses float response.json(), no body cap, unguarded archive chunks | FR-2, FR-24.3 | backend/app/modules/m1_acquisition/adapters/sec_edgar_client.py | Decimal-safe bounded parsing and per-chunk error isolation. | pending targeted reproduction | pending |
| RM-05 | AUD-027 | P2 | edgar_parser skips 10-K/A & 10-Q/A, uses 1970-01-01/filingDate fallbacks; filing_events rejects list items | FR-2, FR-3 | backend/app/modules/m1_acquisition/domain/edgar_parser.py | Explicit missing dates fail closed; amendments versioned; OBS-001 verified against live SEC submissions JSON. | pending targeted reproduction | pending |
| RM-05 | AUD-040 | P2 | Permanent table caches, unverified BEA tables, UNSIGNED_LINE_ITEMS gaps, Piotroski 5/7 simplifications | FR-2, FR-3, FR-4 | backend/app/modules/m3_analysis/domain/named_models.py | Document/resolve each during Stage 3-5 backend hardening. | pending targeted reproduction | pending |
| RM-06 | AUD-006 | P1 | config/sic_sectors.yaml lacks Financials mappings, breaking MET-025 exclusion on real banks | FR-4 | config/sic_sectors.yaml | All target SIC groups map to canonical sectors and JPM/BAC Altman Z returns not_applicable. | pending targeted reproduction | pending |
| RM-06 | AUD-007 | P1 | 10-Q cash flow items store 6m/9m YTD cumulative values alongside 3m income items | FR-2, FR-3, FR-4 | backend/app/modules/m1_acquisition/domain/edgar_parser.py | Standalone 3m vs YTD duration is tracked explicitly and flows with mismatched durations are never mixed. | pending targeted reproduction | pending |
| RM-06 | AUD-009 | P1 | M3 prior lookup and M4 RULE-005 bridge across missing/gap periods | FR-4, FR-5 | backend/app/modules/m3_analysis/domain/engine.py | Missing intervening periods break consecutive runs and growth comparisons return insufficient_data. | pending targeted reproduction | pending |
| RM-06 | AUD-011 | P1 | Unchecked negative denominators/equity/EPS/EBITDA/prior NI and unclamped tax_rate | FR-4, FR-5 | backend/app/modules/m3_analysis/domain/growth.py | All negative-denominator/equity cases match explicit financial conventions and RULE-003 catches negative equity. | pending targeted reproduction | pending |
| RM-06 | AUD-029 | P2 | Hardcoded domain thresholds/versions violate Rule 10 | Hard Rule 10, FR-6 | backend/app/modules/m2_validation/domain/rules_consistency.py | All thresholds/versions read from config/*.yaml with single source of truth. | pending targeted reproduction | pending |
| RM-06 | AUD-040 | P2 | Permanent table caches, unverified BEA tables, UNSIGNED_LINE_ITEMS gaps, Piotroski 5/7 simplifications | FR-2, FR-3, FR-4 | backend/app/modules/m3_analysis/domain/named_models.py | Document/resolve each during Stage 3-5 backend hardening. | pending targeted reproduction | pending |
| RM-07 | AUD-009 | P1 | M3 prior lookup and M4 RULE-005 bridge across missing/gap periods | FR-4, FR-5 | backend/app/modules/m3_analysis/domain/engine.py | Missing intervening periods break consecutive runs and growth comparisons return insufficient_data. | pending targeted reproduction | pending |
| RM-07 | AUD-010 | P1 | RULE-007 suppresses independent revenue-vs-OCF leg when receivables are missing | FR-5 | backend/app/modules/m4_risk/domain/rule_007_sales_cash_divergence.py | Each divergence leg evaluates independently and unavailable legs are reported explicitly. | pending targeted reproduction | pending |
| RM-07 | AUD-011 | P1 | Unchecked negative denominators/equity/EPS/EBITDA/prior NI and unclamped tax_rate | FR-4, FR-5 | backend/app/modules/m3_analysis/domain/growth.py | All negative-denominator/equity cases match explicit financial conventions and RULE-003 catches negative equity. | pending targeted reproduction | pending |
| RM-07 | AUD-021 | P2 | M5 peer comparison omits currency and unit alignment checks | FR-8 | backend/app/modules/m5_peers/domain/comparison.py | Mixed-currency/unit peer metrics marked not_comparable with explicit reason. | pending targeted reproduction | pending |
| RM-07 | AUD-022 | P2 | M5 aborts whole comparison (422) or metric if one peer lacks data | FR-8 | backend/app/modules/m5_peers/api.py | Eligible peers still produce median/range if MIN_PEERS remain; excluded peers listed with reasons. | pending targeted reproduction | pending |
| RM-07 | AUD-028 | P2 | RULE-008 fires false findings under default price.provider=none; m4 matches period_end only | FR-5 | backend/app/modules/m4_risk/domain/rule_008_data_quality.py | Distinguish unconfigured provider from corrupt data; match M4 metrics by (metric_id, period_end, period_type). | pending targeted reproduction | pending |
| RM-07 | AUD-029 | P2 | Hardcoded domain thresholds/versions violate Rule 10 | Hard Rule 10, FR-6 | backend/app/modules/m2_validation/domain/rules_consistency.py | All thresholds/versions read from config/*.yaml with single source of truth. | pending targeted reproduction | pending |

Shared issue rows remain open until all milestone components are verified. Root causes and regression tests are recorded as each issue is reproduced.

## RM-02 checkpoint

- Found benchmark runner ignored arguments and allowed `.env` provider selection. Added explicit M7 deterministic execution boundary and process-local socket guard. First baseline run in progress.
- Found deterministic M8 verification was labelled `llm_verified`; corrected mode in deterministic draft path.
- Repeated supported numbers were counted as unsupported; scorer correction in progress.
- Per-request cookie usage removed from four security requests; warning-as-error test pending.

## RM-03 through RM-07

Pending RM-02 reproducible baseline. No work claimed complete.

## Next action

Complete three independent benchmark runs, score and compare them, then run warning-as-error tests and `make check`.
