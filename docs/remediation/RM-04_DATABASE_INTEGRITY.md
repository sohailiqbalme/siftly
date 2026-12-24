# RM-04 — Database Integrity

**Date:** 2026-12-23  
**Baseline:** `main` @ `2600d95` plus uncommitted RM-02..RM-07 working tree (preserved; nothing committed, pushed or deployed)  
**Scope:** AUD-008, AUD-012, AUD-024, AUD-025, AUD-040 (cache part). Evidence detail: `RM_02_TO_07_PROGRESS.md`; consolidated view: `RM_02_TO_07_FINAL_REPORT.md`.

## Issue outcomes

| Issue | Severity | Finding | Status (local, uncommitted) | Evidence |
|---|---|---|---|---|
| `AUD-008` | P1 | metric_results lacks period_type; DB reload mixes annual/quarterly trends | **partial** | Migration 0012 period_type + 0013 duration_kind; app writes/reads both; trends never mix annual/quarterly/cumulative/point-in-time/unknown; ambiguous legacy stays NULL. SQLite-verified only; Postgres execution unverified (no Docker/psql in VM). |
| `AUD-012` | P1 | evidence_records widths smaller than Evidence contract max_length | **partial** | Migration 0011 widens to 1000/1000/256; max-size round-trip + explicit over-limit rejection tests. SQLite does not enforce varchar; Postgres round-trip unverified. |
| `AUD-024` | P2 | Immutability ORM-only; M1 overwrites statements in place | **partial** | Versioned statement rows + supersession + cutoff selection (no future leakage), identical re-ingest idempotent, snapshots retain original evidence; ORM before_update/before_delete; Postgres triggers in 0013 with SET LOCAL bypass. Trigger execution Postgres-unverified. Price-bar corrections bump version in place; prior values not retained row-wise (snapshot evidence retains displayed figures). |
| `AUD-025` | P2 | Uniqueness/FK/precision gaps in canonical schema | **partial** | 0013 lineage/risk/peer/price uniqueness, snapshot user FK ON DELETE SET NULL, composite indexes, OHLC-envelope + vocabulary CHECKs, Numeric(38,12) metric/peer + Numeric(28,8) OHLC with deterministic quantization (ROUND_HALF_UP, 12dp) and fit validation, fail-closed preflight. SQLite-verified; Postgres unverified. |
| `AUD-040` | P2 | Permanent table caches, unverified BEA tables, unsigned line items, Piotroski 5/7 | **partial** | Permanent _TABLE_CACHE eliminated M1-M6 (fresh reflection, live-DDL test); unsigned items documented per item, no blind abs(); Piotroski signal 5/7 fixed in RM-06. BEA T10101/T20804 config-driven and fixture/docs-verified only, NOT live-verified (key activation + live check pending) - this keeps AUD-040 partial. |

## Implementation summary

- Migrations 0011 (evidence 1000/1000/256) and 0012 (metric period_type, ambiguous legacy NULL) verified, not redone; 0013 adds statement lineage/versioning, metric duration_kind, risk period_type, snapshot user FK SET NULL, uniqueness, CHECKs, composite indexes, Numeric(38,12)/(28,8), Postgres immutability triggers with SET LOCAL bypass; fail-closed preflight; downgrade refuses data-losing steps.
- App writes/reads period_type+duration_kind, trends never mix; restatements versioned with supersession/cutoff; ORM before_delete added; permanent table caches eliminated M1-M6.
- Decimal quantization at build time so value = evidence result = stored figure; persistence validates exact fit, fails closed; no silent DB rounding.
- SQLite migration verification: fresh head, upgrade from 0010 with representative data, ambiguous backfill NULL, clean downgrade/re-upgrade, preflight-blocker and downgrade-refusal paths.

## Partial / blocked / limits

- Postgres 18 execution UNVERIFIED: no Docker/psql in this VM. Triggers, FK, varchar enforcement and Numeric behaviour must be verified on disposable Postgres 18 before release. SQLite results do not claim production safety.
- Price-bar corrections bump version in place; prior values not retained row-wise.

## Verification (final phase, this tree)

- Full backend 1683 passed / 6 skipped (all skips: docker compose CLI absent); integration 197 passed; frontend 380, mobile 111, Playwright 11, production build passed; ruff/mypy (396 files)/import-linter (3 kept)/format clean. `make check` aggregate exit 2 solely from the drift step comparing uncommitted generated files against HEAD; regeneration byte-identical (no generator drift).
- Skipped is not passed; blocked items are named above, not hidden. No production-readiness claim is made.

## Rollback

Work is uncommitted: rollback is discarding the relevant working-tree paths after owner review (no commit to revert). Database rollback: migrations 0013/0014 downgrades refuse data-losing steps; test downgrade on disposable Postgres 18 before relying on it. Do not discard without explicit owner instruction — the tree also contains other milestones' work.
