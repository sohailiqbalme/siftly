---
id: DOC-EVIDENCE
title: Evidence and Provenance
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Evidence and Provenance

## Status
Draft. The Evidence contract is the most important contract in the system. It is DRAFT
and needs team approval (Phase 6, `backend/app/contracts/evidence.py`).

## Evidence record (FR-9)
Source, filing or field, formula, inputs, timestamp, version. Every significant value and
finding records its provenance: provider, reporting period, metric, input values, formula,
result, rule, threshold, peer group, timestamp.

## Rules
- Every number shown to a user comes from deterministic code and has an Evidence record.
- Each output is labelled: provider-retrieved value, system-calculated value, rule-produced
  finding, or LLM-generated text.
- Each completed analysis is stored as an immutable snapshot.

## Source panel, links and surface inventory (Phase 03)

- Surface-by-surface evidence wiring (present / not-available /
  interface-only, with the missing dependency named) is inventoried in
  `docs/evidence/surface-inventory.md` and checked by
  `backend/tests/architecture/test_surface_inventory.py`.
- The source panel (web drawer, mobile evidence screen) shows plain
  meaning, publisher, source, filing/field, exact location, status,
  period, filing date, units, freshness, formula, substituted inputs,
  transformations, result, rounding, assumptions, applicability and
  limitations; a missing field reads "not available", never blank.
  Keyboard focus trap/Escape, screen-reader labels, chart data tables
  and Urdu RTL are covered by component tests; native touch/deep-link
  behaviour remains unverified without a device.
- Original-document links are generated deterministically from trusted
  feed metadata only (`backend/app/core/evidence_links.py`), validated
  for protocol/host/credentials/token/document identity, and fall back
  to the canonical document plus verified locator with an
  access/outage label — never a paywall bypass or token leak.
  `scripts/audit_evidence_links.py` is the repeatable audit (timeout,
  bounded outage-only retries, per-host interval, PSX never fetched);
  dated reports live in `docs/evidence/`.
- Internal labels (metric/rule/requirement/audit codes, project or
  university labels, debug copy) are blocked from assistant text by the
  verifier and stripped by web/mobile plain-text guards. Tickers and
  filing accession numbers stay; technical IDs remain only in the
  login-secured export bundle/API and academic records.
- Errors use one bilingual plain-language shape; every backend code
  has English and Urdu text in the API and in the shared i18n bundles
  (`backend/tests/architecture/test_localized_errors.py`).

## Methodology catalogue (Phase 04)

`config/methodology_catalogue.yaml` records all 26 formulas and 8 risk
rules (expression, variables, units, period, denominator, missing-data
rule, precision, limitations, adaptation, reference status, worked
example, test mapping), derived inputs, and reference records;
`docs/methodology/formula-catalogue.md` is the human methodology page.
`scripts/check_methodology_catalogue.py` runs in CI and fails on
missing/orphan mappings, version drift, wrong worked-example
arithmetic, or an invented book edition/page. Graham & Dodd edition/
pages and the SEC guide edition/section/stable link stay BLOCKED
(no lawfully accessible copy inspected); Piotroski/Altman/Sloan are
verified primary sources with adaptations disclosed. Valuation worked
examples are illustrative arithmetic only — a real-price example is
blocked while the primary price provider is TBD.
