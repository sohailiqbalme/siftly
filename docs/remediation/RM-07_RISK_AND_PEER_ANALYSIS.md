# RM-07 — Risk and Peer Analysis

**Date:** 2026-12-23  
**Baseline:** `main` @ `2600d95` plus uncommitted RM-02..RM-07 working tree (preserved; nothing committed, pushed or deployed)  
**Scope:** AUD-009, AUD-010, AUD-011, AUD-021, AUD-022, AUD-028, AUD-029. Evidence detail: `RM_02_TO_07_PROGRESS.md`; consolidated view: `RM_02_TO_07_FINAL_REPORT.md`.

## Issue outcomes

| Issue | Severity | Finding | Status (local, uncommitted) | Evidence |
|---|---|---|---|---|
| `AUD-009` | P1 | M3 prior lookup and M4 RULE-005 bridge missing/gap periods | **verified** | Consecutive-only prior/prior2/trends (annual 300-430d, quarterly 60-120d), gap reasons named, QoQ/YoY/annual/cumulative distinct; RULE-005 gap-aware consecutive runs + threshold distance same counting; M4 prior only when consecutive. |
| `AUD-010` | P1 | RULE-007 suppresses revenue-vs-OCF leg when receivables missing | **verified** | RULE-007 legs evaluate independently; missing receivables named not-judged, cash leg still fires. |
| `AUD-011` | P1 | Unchecked negative denominators/equity/EPS/EBITDA/prior NI, unclamped tax_rate | **verified** | All-26 formula edge audit: positive-denominator conventions, tax rate [0,1] no clamp, prior-loss growth uncomputed, loss numerators compute; RULE-003 negative/zero equity fires threshold-free; boundary equality never fires; missing never favourable. Conventions in docs/04-specs/formulas.md. |
| `AUD-021` | P2 | M5 peer comparison omits currency/unit alignment | **verified** | Per-peer unit/currency/duration/period/formula-version/quote-date eligibility; dimensionless not rejected for currency; monetary mismatch not_comparable with reason; no invented FX. |
| `AUD-022` | P2 | M5 aborts whole comparison/metric if one peer lacks data | **verified** | Partial peers: missing peer excluded with reason, median/range over eligible >= config min_peers (never reduced), counts/reasons/values/periods preserved, persistence reconstruction tested. |
| `AUD-028` | P2 | RULE-008 false findings under price.provider=none; M4 period_end-only match | **verified** | RULE-008 provider_disabled/missing_credentials = not_configured; unavailable/stale/invalid/corrupt = data_quality. M4 matches metric_id+period_end+period_type+duration from one run. |
| `AUD-029` | P2 | Hardcoded thresholds/versions violate Rule 10 | **verified** | Formula version 1.1.0 config/metrics.yaml SSOT; config/validation.yaml + config/peers.yaml (v1.1.0) new; risk threshold config enabled/sector/unit/source/range validation, D103 nulls preserved, test_only labelled; M8 suggested count from config; invalid config fails closed; snapshots retain version. |

## Implementation summary

- 8 risk rules audited with explicit finding status (triggered/not_triggered/insufficient_data/not_configured/not_applicable/data_quality/cannot_judge); RULE-003 negative-equity, RULE-005 gap-aware, RULE-007 independent legs, RULE-008 provider-state distinction; boundary equality never fires; missing never favourable.
- Peer eligibility per peer; partial-peer comparison; min_peers from config/peers.yaml never reduced; currency/unit/duration/period/formula-version/quote-date checks; median/range only, no ranking, no invented FX.
- Threshold config metadata/range/enabled/sector validation; D103 thresholds remain null (supervisor decision), test_only labelled; no threshold values invented.

## Partial / blocked / limits

- D103 risk thresholds still null awaiting supervisor; rules depending on them cannot fully judge in production configuration.
- Unit coverage at RM-06/07 checkpoint: M3 87%, M4 81%, M5 66% (unit+regression runs; repository/api paths covered by integration suites). Coverage figures are checkpoint-reported, not re-measured in final phase.

## Verification (final phase, this tree)

- Full backend 1683 passed / 6 skipped (all skips: docker compose CLI absent); integration 197 passed; frontend 380, mobile 111, Playwright 11, production build passed; ruff/mypy (396 files)/import-linter (3 kept)/format clean. `make check` aggregate exit 2 solely from the drift step comparing uncommitted generated files against HEAD; regeneration byte-identical (no generator drift).
- Skipped is not passed; blocked items are named above, not hidden. No production-readiness claim is made.

## Rollback

Work is uncommitted: rollback is discarding the relevant working-tree paths after owner review (no commit to revert). Database rollback: migrations 0013/0014 downgrades refuse data-losing steps; test downgrade on disposable Postgres 18 before relying on it. Do not discard without explicit owner instruction — the tree also contains other milestones' work.
