---
id: DOC-RISK-RULES
title: Risk Rules
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Risk Rules

## Status
Complete list of the 8 risk rules (FR-5, FR-21.3, SRS section 3.9). Each rule is
documented with what it checks, its test and its threshold. Thresholds are config
values (FR-6). Where the SRS gives no number, the threshold is marked provisional
and must be confirmed with the supervisor. No threshold number is invented here.

## Rules
- Each rule is deterministic. Each output is a structured finding: rule, inputs, threshold,
  affected periods, result. Labelled as a risk finding or a neutral observation.
- Thresholds are configured without code changes (FR-6). The threshold version used is
  recorded in every finding.
- Every rule has automated tests: pass, fail, edge and missing-data cases (O4, NFR-7).
- A rule with no documentation entry is not finished (FR-21.6).

### RULE-001 — Liquidity risk
**What it checks:** Checks whether the company can pay its short-term bills.
**Test:** Current ratio is below its config value, or quick ratio is below its config value.
**Threshold:** Config value, provisional - confirm with supervisor.
**Source:** FR-5; [25].
### RULE-002 — Profitability risk
**What it checks:** Checks whether the company is losing money or its profit is very thin.
**Test:** Net margin is below its config value, or net income is negative.
**Threshold:** Config value, provisional - confirm with supervisor.
**Source:** FR-5; [25].
### RULE-003 — Leverage risk
**What it checks:** Checks whether the company owes too much compared with what the owners put in.
**Test:** Debt-to-equity is above its config value, or interest coverage is below its config value.
**Threshold:** Config value, provisional - confirm with supervisor.
**Source:** FR-5; [25].
### RULE-004 — Free cash flow risk
**What it checks:** Checks whether the company is left with no free cash after paying for what it needs.
**Test:** Free cash flow is negative, or free cash flow margin is below its config value.
**Threshold:** Config value, provisional - confirm with supervisor.
**Source:** FR-5; [25].
### RULE-005 — Margin pressure
**What it checks:** Checks whether margins are falling over recent periods.
**Test:** Gross margin or operating margin falls for a set number of periods in a row (number of periods is a config value).
**Threshold:** Config value, provisional - confirm with supervisor.
**Source:** FR-5; [25].
### RULE-006 — Divergence - profit up, cash down
**What it checks:** Checks the opposite signal: net income rises while operating cash flow falls in the same period.
**Test:** Net income rises from last period and operating cash flow falls from last period.
**Threshold:** No threshold. The test is a direction check on two periods.
**Source:** FR-5; [4] Sloan (1996).
### RULE-007 — Divergence - sales up, cash down
**What it checks:** Checks the opposite signal: revenue rises while operating cash flow falls, or receivables grow faster than revenue.
**Test:** Revenue rises from last period and operating cash flow falls, or receivables growth is higher than revenue growth.
**Threshold:** No threshold. The test is a direction check on two periods.
**Source:** FR-5; [4] Sloan (1996).
### RULE-008 — Data quality
**What it checks:** Checks whether the data behind a metric or a rule is missing, stale or inconsistent.
**Test:** A needed input is missing, a filing is stale, or a check in FR-3 fails for that input.
**Threshold:** No threshold. The test is the FR-3 validation result.
**Source:** FR-5; FR-3.
## Thresholds
All thresholds live in config files, not in code (FR-6, AGENTS.md hard rule 10).
The threshold version used is recorded in every finding. No threshold number in
this file is final until the supervisor confirms it.
