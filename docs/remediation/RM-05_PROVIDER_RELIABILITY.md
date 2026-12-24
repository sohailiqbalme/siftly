# RM-05 — Provider Reliability

**Date:** 2026-12-23  
**Baseline:** `main` @ `2600d95` plus uncommitted RM-02..RM-07 working tree (preserved; nothing committed, pushed or deployed)  
**Scope:** AUD-013, AUD-014, AUD-026, AUD-027, AUD-040 (BEA/unsigned parts). Evidence detail: `RM_02_TO_07_PROGRESS.md`; consolidated view: `RM_02_TO_07_FINAL_REPORT.md`.

## Issue outcomes

| Issue | Severity | Finding | Status (local, uncommitted) | Evidence |
|---|---|---|---|---|
| `AUD-040` | P2 | Permanent table caches, unverified BEA tables, unsigned line items, Piotroski 5/7 | **partial** | Permanent _TABLE_CACHE eliminated M1-M6 (fresh reflection, live-DDL test); unsigned items documented per item, no blind abs(); Piotroski signal 5/7 fixed in RM-06. BEA T10101/T20804 config-driven and fixture/docs-verified only, NOT live-verified (key activation + live check pending) - this keeps AUD-040 partial. |
| `AUD-013` | P1 | MacroService 300s negative cache can exhaust BLS quota | **verified (local, uncommitted; live provider unverified)** | Per-source cache, TTL by failure class (permanent/rate-limit/auth/quota configurable in config/providers.yaml), single-flight, recovery tests; backend codes rate_limited/authentication_failed/quota_exhausted. Frontend labels for the new codes were added in Slice C closure (2026-12-24): authentication_failed/quota_exhausted joined rate_limited in the shared known-code set with EN+UR labels on web and mobile, parity-tested; BEA PCE failures now keep their auth/rate/quota class instead of flattening to a generic transient. AUD-013 backend+labels verified locally; live-provider behaviour still unverified (no BEA key configured). |
| `AUD-014` | P1 | DUPLICATE_PRICE_BAR ignores provider/instrument; VAL-015 flags near-breakeven swings | **verified** | Duplicate identity instrument+date+provider+basis (version = correction counter), exact-occurrence flagging; VAL-015 signed-swing scope with zero/small/large/multiplier tests. Note: AUD-014 was not listed under RM-05 in roadmap 18; implemented in RM-05 per progress matrix (deviation recorded). |
| `AUD-026` | P2 | SEC EDGAR float JSON, no body cap, unguarded archive chunks | **verified** | Decimal-safe JSON (parse_float=Decimal), 64 MiB config body cap, timeout/bounded retries/Retry-After, pacing <=10 req/s, per-archive-chunk isolation+alignment+dedupe+truncation flag, provenance log (URL/status/bytes/SHA-256/time). Fake-transport matrix 200/404/429/500/503/timeout/malformed/empty/oversized/partial/concurrent. No live SEC calls. |
| `AUD-027` | P2 | edgar_parser skips 10-K/A & 10-Q/A, 1970/filingDate fallbacks; filing_events list items | **verified** | 10-K/A + 10-Q/A parsed and versioned via RM-04 lineage; no 1970/fabricated dates, missing report/filing date skips+flags; period_start/acceptance_at/retrieved_at explicit-or-None; filing_events list items accepted, OBS-001 scope retained. Live SEC submissions check not run (no live calls in scope). |

## Implementation summary

- Macro per-source cache, TTL by failure class in config/providers.yaml, single-flight, only expired sources refetch.
- SEC client Decimal-safe, body-capped, paced, chunk-isolated, provenance-logged; fake-transport acceptance matrix.
- Amendments versioned; fabricated dates removed; filing_events list items; exact duplicate identity; VAL-015 signed-swing scope.
- BEA tables config-driven; unsigned-item sign semantics documented per item; OpenAPI + generated types regenerated.

## Partial / blocked / limits

- BEA NOT live-verified (fixture/docs only; key activation + live shape check pending). Live SEC check not run.
- Frontend labels for rate_limited/authentication_failed/quota_exhausted: done in Slice C closure (2026-12-24), EN+UR, web+mobile, no redesign, existing black-and-white theme tokens only. Evidence: artifacts/provider-benchmark-closure.json.
- Primary price provider still TBD (not picked); Tiingo backup only; no thresholds invented.

## Verification (final phase, this tree)

- Full backend 1683 passed / 6 skipped (all skips: docker compose CLI absent); integration 197 passed; frontend 380, mobile 111, Playwright 11, production build passed; ruff/mypy (396 files)/import-linter (3 kept)/format clean. `make check` aggregate exit 2 solely from the drift step comparing uncommitted generated files against HEAD; regeneration byte-identical (no generator drift).
- Skipped is not passed; blocked items are named above, not hidden. No production-readiness claim is made.

## Rollback

Work is uncommitted: rollback is discarding the relevant working-tree paths after owner review (no commit to revert). Database rollback: migrations 0013/0014 downgrades refuse data-losing steps; test downgrade on disposable Postgres 18 before relying on it. Do not discard without explicit owner instruction — the tree also contains other milestones' work.
