---
id: DOC-RISK-RULES
title: Risk Rules
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Risk Rules

## Status
Draft. At least 8 risk rules (FR-5), plus divergence detection.

## Rule areas (FR-5)
Liquidity, profitability, leverage, free cash flow, margin pressure, data quality.
Divergent signals, such as net income rising while operating cash flow falls.

## Rules
- Each rule is deterministic. Each output is a structured finding: rule, inputs, threshold,
  affected periods, result. Labelled as a risk finding or a neutral observation.
- Thresholds are configured without code changes (FR-6). The threshold version used is
  recorded in every finding.
- `TODO`: write each rule (RULE-001...) with its definition and threshold.
