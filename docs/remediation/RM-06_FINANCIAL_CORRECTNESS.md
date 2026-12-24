# RM-06 — Financial Correctness

**Date:** 2026-12-23  
**Baseline:** `main` @ `2600d95` plus uncommitted RM-02..RM-07 working tree (preserved; nothing committed, pushed or deployed)  
**Scope:** AUD-006, AUD-007, AUD-009, AUD-011, AUD-029, AUD-040 (Piotroski part). Evidence detail: `RM_02_TO_07_PROGRESS.md`; consolidated view: `RM_02_TO_07_FINAL_REPORT.md`.

## Issue outcomes

| Issue | Severity | Finding | Status (local, uncommitted) | Evidence |
|---|---|---|---|---|
| `AUD-040` | P2 | Permanent table caches, unverified BEA tables, unsigned line items, Piotroski 5/7 | **partial** | Permanent _TABLE_CACHE eliminated M1-M6 (fresh reflection, live-DDL test); unsigned items documented per item, no blind abs(); Piotroski signal 5/7 fixed in RM-06. BEA T10101/T20804 config-driven and fixture/docs-verified only, NOT live-verified (key activation + live check pending) - this keeps AUD-040 partial. |
| `AUD-006` | P1 | sic_sectors.yaml lacks Financials; MET-025 exclusion fails on real banks | **verified** | config/sic_sectors.yaml v1.1.0 canonical sectors, ranges/exact/description; JPM/BAC 6021 and GS/MS 6211 Financials, MET-025 not_applicable; explicit Unknown; empty psx_sector extension; sector_classification.py strict validation. Visa 7389 Unknown by design (not guessed). |
| `AUD-007` | P1 | 10-Q cash flows store 6m/9m YTD alongside 3m income items | **partial** | Per-item durations contract+parser+migration 0014; standalone derivation Q2=H1-Q1, Q3=9M-H1 compatible-only with evidence; cumulative withheld -> insufficient_data. Legacy rows without durations pass as unknown; old quarterly flows cannot be proven standalone - keeps AUD-007 partial. |
| `AUD-009` | P1 | M3 prior lookup and M4 RULE-005 bridge missing/gap periods | **verified** | Consecutive-only prior/prior2/trends (annual 300-430d, quarterly 60-120d), gap reasons named, QoQ/YoY/annual/cumulative distinct; RULE-005 gap-aware consecutive runs + threshold distance same counting; M4 prior only when consecutive. |
| `AUD-011` | P1 | Unchecked negative denominators/equity/EPS/EBITDA/prior NI, unclamped tax_rate | **verified** | All-26 formula edge audit: positive-denominator conventions, tax rate [0,1] no clamp, prior-loss growth uncomputed, loss numerators compute; RULE-003 negative/zero equity fires threshold-free; boundary equality never fires; missing never favourable. Conventions in docs/04-specs/formulas.md. |
| `AUD-029` | P2 | Hardcoded thresholds/versions violate Rule 10 | **verified** | Formula version 1.1.0 config/metrics.yaml SSOT; config/validation.yaml + config/peers.yaml (v1.1.0) new; risk threshold config enabled/sector/unit/source/range validation, D103 nulls preserved, test_only labelled; M8 suggested count from config; invalid config fails closed; snapshots retain version. |

## Implementation summary

- SIC canonical sectors v1.1.0; JPM/BAC/GS/MS Financials; Altman MET-025 not_applicable; explicit Unknown; PSX extension empty by design.
- Per-item durations + migration 0014; standalone-quarter derivation compatible-only with evidence; cumulative withheld -> insufficient_data.
- Gap-safe priors/trends/growth; all-26 formula edge conventions; Piotroski signal 5 original leverage (LT debt/avg assets), signal 7 split-factor aware, annual-only; catalogue example 7->8; formula version 1.1.0 config SSOT.
- Golden expected changed for AMZN/MSFT/NVDA only, recomputed with independent calculator; final phase re-ran calculator --check on all 10 fixtures (all CHECK OK) and golden suite 12 passed. Benchmark regenerated under formula 1.1.0 (MSFT Piotroski 5->6 on A05/D05), 62/62.

## Partial / blocked / limits

- Golden expected files are normally do-not-touch: AMZN/MSFT/NVDA changes flagged for Sohail review before any commit.
- Legacy statements without durations pass as unknown; Visa 7389 Unknown by design; split handling needs split data.

## Verification (final phase, this tree)

- Full backend 1683 passed / 6 skipped (all skips: docker compose CLI absent); integration 197 passed; frontend 380, mobile 111, Playwright 11, production build passed; ruff/mypy (396 files)/import-linter (3 kept)/format clean. `make check` aggregate exit 2 solely from the drift step comparing uncommitted generated files against HEAD; regeneration byte-identical (no generator drift).
- Skipped is not passed; blocked items are named above, not hidden. No production-readiness claim is made.

## Rollback

Work is uncommitted: rollback is discarding the relevant working-tree paths after owner review (no commit to revert). Database rollback: migrations 0013/0014 downgrades refuse data-losing steps; test downgrade on disposable Postgres 18 before relying on it. Do not discard without explicit owner instruction — the tree also contains other milestones' work.
