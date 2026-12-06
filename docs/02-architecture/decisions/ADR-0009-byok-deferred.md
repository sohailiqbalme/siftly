---
id: DOC-ADR-0009
title: BYOK deferred, do not build
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# ADR-0009: BYOK deferred, do not build
Status: accepted
Date: 2026-12-06
## Context
User decision 2026-12-06. BYOK conflicts with NFR-5 and NFR-9 and breaks reproducible evaluation.
## Decision
Bring-your-own-key is deferred. Do not build it.
## Why
See Context. This decision follows the SRS Word file and the panel rulings where they apply.
## Consequences
Login design must allow a secure encrypted key store later, but BYOK itself is out of scope.
