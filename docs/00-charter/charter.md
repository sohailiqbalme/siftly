---
id: DOC-CHARTER
title: Project Charter
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Project Charter

## Goal
A web and mobile, evidence-grounded decision-support system for companies in any market.
The first version uses US companies (SEC EDGAR filings + a licensed price provider).
The system is universal and market-independent: any market is added through a data adapter.
US is the first market, not a limit. The application must never say US only.

## Scope
In: companies in any market (first version: US companies), deterministic analysis, risk rules,
peer comparison, evidence-based assistant, user accounts and login, web app and mobile app,
voice in the assistant, English and Urdu.
Out: trading, price prediction, buy/sell/hold advice, personalised advice, BYOK (deferred).

## Objectives
O1 requirements, literature review, architecture, database design. O2 ingestion for at least
30 companies, 5+ sectors, flag 100% of seeded invalid records. O3 metrics. O4 risk rules.
O5 peer comparison. O6 evidence and reporting. O7 explanation and assistant. O8 interface
(web, mobile, login). O9 testing and evaluation.

## Success criteria
All FR-1 to FR-24 built, tested and linked in the RTM. All NFR targets met or confirmed
with the supervisor and then met. 100% complete production-ready system by end of FYP-II.

## Team
Four members, roles only, no names in this file. Supervisor: Dr. Jibran Mir. See
`docs/06-management/raci.md` (`TODO(team)`).

## Open questions
See `docs/00-charter/understanding.md`. Supervisor confirmation still owed for: provisional
NFR targets, price provider, LLM provider/model/cost, charting library, E2E test tools,
FR-19/FR-20 SRS wording, 30-company list.
