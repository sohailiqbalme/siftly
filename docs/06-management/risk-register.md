---
id: DOC-RISK-REGISTER
title: Risk Register
version: 0.2
status: draft
owner: TODO(team)
last_updated: 2026-12-06
---

# Risk Register

Every risk has a likelihood (Low, Medium or High), an impact (Low, Medium or High), a fix
and an owner by role, not by name. No numbers are invented. The register is reviewed before
each release. A risk is only closed when its fix is done and tested. The five biggest risks
are also in the SRS Word file, Section 3.10, Table 3.19.

| ID | Risk | Likelihood | Impact | Mitigation | Owner (role) | Status |
|---|---|---|---|---|---|---|
| RISK-001 | Price provider unconfirmed (no licensed vendor yet) | High | High | Decide the primary provider with the supervisor; Tiingo backup only; the price adapter lets the provider change without changing the engines | Member 1 (Data In) | Open |
| RISK-002 | LLM provider/model/cost unconfirmed | High | High | Decide provider, model, cost budget at the end-of-project session (FYP-I is complete and the decision is still open); cost logged per call (NFR-9); deterministic fallback if the LLM is off | Member 4 (Assistant) | Open |
| RISK-003 | Data coverage and licensing (free-tier internal-use only) | Medium | Medium | Show only calculated metrics and reports, never republish raw prices; confirm licence with supervisor | Member 1 (Data In) | Open |
| RISK-004 | Claim verifier cannot remove all errors | Medium | High | Verifier + deterministic fallback; NFR-3 evaluation (95% / 90%) on 50 questions | Member 2 (Analysis) | Open |
| RISK-005 | Educational use only; no advice | Medium | High | Not-advice notice (FR-14), scope guard (FR-13), assistant declines advice questions | Member 4 (Assistant) | Open |
| RISK-006 | Login security (tokens, lockout, reset) | Medium | High | FR-19, NFR-10, audit log; token storage choice with a reason; rate limiting and lockout | Member 4 (Assistant) / shared | Open |
| RISK-007 | Urdu RTL layout | Medium | Low | RTL checks on web and mobile; Urdu interface tests | Member 3 (Screens) | Open |
| RISK-008 | NFR targets provisional | High | Low | Confirm all NFR targets with the supervisor | All members | Open |
| RISK-009 | Price provider goes down, or changes its terms or limits | Medium | High | Fallback to the backup provider; use cached data where the licence allows; show "not available" for the missing part, never a guessed value (FR-24.3) | Member 1 (Data In) | Open |
| RISK-010 | LLM cost explodes, or the provider changes or retires the model | Medium | High | Cost budget decided at the end-of-project session (FYP-I is complete and the budget is still TBD); cost logged per call (NFR-9); model name pinned in config, never in code; deterministic fallback if the LLM is off | Member 4 (Assistant) | Open |
| RISK-011 | A security hole is found in the system or in a library | Medium | High | FR-23 rules (threat model, OWASP basics, prompt injection guard, no secrets); dependency scanning on every build; rotate keys on a leak; security test set in NFR-10 before each release | All members | Open |
| RISK-012 | A team member leaves, a supervisor decision comes late, or the mobile app is delayed | Medium | Medium | Work split by module with written specs; one commit per phase; docs kept in step with code; decisions asked one at a time, early; mobile is built on the same backend and API, so a delay does not block the web app | All members | Open |
