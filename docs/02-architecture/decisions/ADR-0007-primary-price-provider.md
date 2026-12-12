---
id: DOC-ADR-0007
title: Primary licensed price provider
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-12
---

# ADR-0007: Primary licensed price provider
Status: SUPERSEDED in part by the free-provider adapters (D93–D98,
2026-12-12) — see the annotation below. The original text is kept as
history; do not delete it.
Date: 2026-12-06

## Annotation 2026-12-12 (audit fix batch)
Sohail's ruling (no budget for paid things, free only, universal
adapters) supersedes the "not decided yet" state below for the free
tier: Twelve Data Basic and Massive Stocks Basic free end-of-day
adapters are built behind the `MarketDataSource` port
(config-selected, unadjusted bars, identity verified, fail-closed
without a key), and Treasury/BLS/BEA macro adapters sit behind the
`MacroDataSource` port. The free licences are personal/internal
non-display, so the raw close is never returned or displayed (D99).
What remains open from this ADR: a primary *licensed* provider for
any public/commercial deployment (B2). Tiingo stays backup-only and
unimplemented; Yahoo stays rejected. Decisions: D93–D95, D98, D99 in
`docs/06-management/pending-decisions.md` §21–§22.
## Context
SEC EDGAR gives no prices. Prices need a separate licensed provider.
## Decision
Not decided yet.
## Why
See Context. This decision follows the SRS Word file and the panel rulings where they apply.
## Consequences
Tiingo is backup only, never primary. Twelve Data is a named backup alternative. Yahoo is rejected. Do not pick a provider yourself.
