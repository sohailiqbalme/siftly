---
id: DOC-PRD
title: Product Requirements Document
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Product Requirements Document

## Problem
Non-expert investors cannot tell which numbers in a company report are true, where they came
from, or what they mean. Existing tools show numbers without evidence, or give advice.

## Users
Retail investor / student user. Developer / maintainer. Admin (maintainer account, FR-19).

## Product
An evidence-grounded decision-support system. Data comes from SEC EDGAR (filings) and a
licensed price provider (TBD). Fixed formulas calculate metrics. Written risk rules produce
findings. Peers are compared by median and range only. Every figure has an Evidence record.
The LLM only explains validated results, with a claim verifier and a deterministic fallback.

## Requirements
See `srs.md` (FR-1 to FR-20) and `rtm.md`. Status of each requirement: proposed.

## Non-goals
Trading, price prediction, buy/sell/hold advice, personalised advice, BYOK (deferred).

## Open questions
Price provider (TBD), LLM provider/model/cost (TBD), charting library (TBD), E2E test tools
(TBD), NFR targets (provisional), 30-company list (unapproved candidate set).
