---
id: DOC-ADR-0005
title: Languages English and Urdu, Urdu right-to-left
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# ADR-0005: Languages English and Urdu, Urdu right-to-left
Status: accepted
Date: 2026-12-06
## Context
Panel requirement, non-negotiable.
## Decision
The whole system works in English and Urdu. The user can switch language at any time. Urdu screens are right-to-left. English is the default.
## Why
See Context. This decision follows the SRS Word file and the panel rulings where they apply.
## Consequences
All user text goes through i18n. Numbers, tickers, formulas and source names stay unchanged.
