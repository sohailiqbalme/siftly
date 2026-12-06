---
id: DOC-RISK-REGISTER
title: Risk Register
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Risk Register

| ID | Risk | Impact | Mitigation | Status |
|---|---|---|---|---|
| RISK-001 | Price provider unconfirmed (no licensed vendor yet) | Prices cannot be loaded | Tiingo backup only; decide the primary provider with the supervisor | Open |
| RISK-002 | LLM provider/model/cost unconfirmed | Assistant cannot be built | Decide provider, model, cost budget in FYP-I | Open |
| RISK-003 | Data coverage and licensing (free-tier internal-use only) | Raw prices cannot be republished | Show only calculated metrics and reports; confirm licence with supervisor | Open |
| RISK-004 | Claim verifier cannot remove all errors | Wrong numbers could be shown | Verifier + deterministic fallback; NFR-3 evaluation (95% / 90%) | Open |
| RISK-005 | Educational use only; no advice | Misuse as financial advice | Not-advice notice (FR-14), scope guard (FR-13) | Open |
| RISK-006 | Login security (tokens, lockout, reset) | Account takeover | FR-19.10, NFR-10, audit log; token storage choice with a reason | Open |
| RISK-007 | Urdu RTL layout | Broken screens in Urdu | RTL checks on web and mobile; Urdu interface tests | Open |
| RISK-008 | NFR targets provisional | Targets may change | Confirm all NFR targets with the supervisor | Open |
