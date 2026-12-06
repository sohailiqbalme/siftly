---
id: DOC-ADR-0001
title: Universal and market-independent system
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# ADR-0001: Universal and market-independent system
Status: accepted
Date: 2026-12-06
## Context
The project must work for any country's market, not only the US. SEC EDGAR is openly available, so the US is the first dataset.
## Decision
The system is universal and market-independent; the US is the first market, any other market later through an adapter.
## Why
See Context. This decision follows the SRS Word file and the panel rulings where they apply.
## Consequences
US is the first market. Any other market is added through a data adapter. No hard-coded market logic. The application must never say US only.
