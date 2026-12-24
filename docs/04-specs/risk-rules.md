---
id: DOC-RISK-RULES
title: Risk Rules
version: 0.3
status: draft
owner: TODO
last_updated: 2026-12-24
---

# Risk Rules

## Status
Complete list of the 8 risk rules (FR-5, FR-21.3, SRS section 3.9). Each rule is
documented with what it checks, its test and its threshold. Thresholds are config
values (FR-6). The seven RULE-001–RULE-005 values are project-defined
screening parameters decided internally under D103 (2026-12-24,
`docs/decisions/D103_RISK_THRESHOLDS.md`): early-warning floors/maxima for
this educational system, not regulatory requirements and not universal
"healthy company" standards.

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
**Threshold:** Config value, project-defined (D103): current ratio minimum 1.2x, quick ratio minimum 0.8x. Financials excluded (rule-level `applicable_sectors`).
**Source:** FR-5; [25].
### RULE-002 — Profitability risk
**What it checks:** Checks whether the company is losing money or its profit is very thin.
**Test:** Net margin is below its config value, or net income is negative.
**Threshold:** Config value, project-defined (D103): net margin minimum 0.02 (2%).
**Source:** FR-5; [25].
### RULE-003 — Leverage risk
**What it checks:** Checks whether the company owes too much compared with what the owners put in.
**Test:** Debt-to-equity is above its config value, or interest coverage is below its config value.
**Threshold:** Config value, project-defined (D103): debt-to-equity maximum 2.0x, interest coverage minimum 2.0x. Financials excluded (rule-level `applicable_sectors`).
**Source:** FR-5; [25].
### RULE-004 — Free cash flow risk
**What it checks:** Checks whether the company is left with no free cash after paying for what it needs.
**Test:** Free cash flow is negative, or free cash flow margin is below its config value.
**Threshold:** Config value, project-defined (D103): FCF margin minimum 0.02 (2%). Financials excluded (rule-level `applicable_sectors`).
**Source:** FR-5; [25].
### RULE-005 — Margin pressure
**What it checks:** Checks whether margins are falling over recent periods.
**Test:** Gross margin or operating margin falls for a set number of periods in a row (number of periods is a config value).
**Threshold:** Config value, project-defined (D103): 2 consecutive declining periods.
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
## Observation (not a risk rule): OBS-001 — Filing-event evidence
Added night run T5 (2026-12-13). This is a documented **observation tile**,
not a ninth risk rule: the 8 SRS rules above are unchanged, OBS-001 never
enters the M4 risk engine, produces no finding label, no score, no ranking
and no advice. D102 was decided internally (2026-12-24,
`docs/decisions/D102_FILING_OBSERVATIONS.md`): 365-day lookback, neutral
wording — an event is dated filing evidence, never labelled distress or
fraud.

### OBS-001 — Filing-event evidence
**What it checks:** Whether the company's SEC submissions filing list
contains a late-filing notice (NT 10-K / NT 10-Q, including amendments)
or a current report carrying Item 4.01 (change in the outside auditor) or
Item 4.02 (earlier financial statements should no longer be relied on).
**Test:** Deterministic feed-field match only — `form` in the config
late-notice forms, or `form` 8-K/8-K/A with `4.01`/`4.02` as a token of
the feed `items` field. No filing body is read and no free text is
interpreted. Each event stores form, item, filing date, report date,
accession number and the SEC Archives filing link. The check stores the
earliest-to-latest filing date of the feed rows actually read, so the
empty result reads "none found in the data checked" with that date
range — never "no problems". A missing, empty or malformed feed fails
closed as `not_available` with no range.
**Threshold:** None. There is no count, age or severity threshold and no
score. `lookback_days` in config is 365 (D102 internal decision): only
feed rows dated within the last 365 days are checked, and the checked
range shown is bounded to that window.
**Source:** SEC EDGAR submissions feed via the existing M1 client
(10 req/s cap, declared User-Agent; no extra request — the feed already
fetched for ingestion is reused). Config: `filing_event_observation` in
`config/risk_rules.yaml`. Endpoint:
`GET /api/v1/acquisition/companies/{company_id}/filing-events`.
Storage: `filing_event_checks` + `filing_events` (migration
`0008_filing_event_evidence`), append-only per ingestion.
**Limits:** The feed window is what the submissions response returns
(recent rows, plus archived chunks only under the existing client's
archive rule), so the checked range can be shorter than the company's
full history — the range is always shown. An 8-K item token says the
item was reported; what happened inside the filing is not read or
summarised here.

## Thresholds
All thresholds live in config files, not in code (FR-6, AGENTS.md hard rule 10).
The threshold version used is recorded in every finding; the shipped version
is `1.0.0-project-defined` (D103). Equality at a limit never fires a
below-minimum/above-maximum leg; RULE-005 fires at exactly the configured
count of consecutive falls. RULE-001/003/004 do not apply to the Financials
sector (explicit `not_applicable` finding; `Unknown` sector is still judged).
Exclusion is rule-level in the current engine, so the threshold-free legs
inside RULE-003/004 also do not evaluate for Financials — see the deviation
note in `docs/decisions/D103_RISK_THRESHOLDS.md`.

## Distance to the set limit ("What would have to change?", night run T10A)
Every finding carries one `threshold_distances` entry per threshold leg of
its rule: the figure, the configured limit, the absolute gap, the gap as a
percent of the limit where that is meaningful (never for a zero limit or a
count of periods), and whether the figure sits above, below or exactly at
the limit. It is deterministic arithmetic on the reported figure and the
set limit only — no advice, no score, no ranking, no prediction. The web
and mobile finding tiles show it in plain English and Urdu under "What
would have to change?", with a line stating it is not advice; every
distance number is backed by a `distance:*` Evidence input.

Fail-closed states (the shipped D103 thresholds are set, so
`limit_not_set` now occurs only if a value is set back to null in config):
- `limit_not_set` — the leg's threshold is null, so no distance is shown;
  the tile reads "the limit for this check is not set yet". A threshold is
  never invented to fill this in.
- `figure_not_available` — a limit is set but the figure did not compute.
- `not_enough_periods` — RULE-005 only: too little margin history to count
  falls in a row against the set period limit.
- `no_limit_for_this_check` — RULE-006–RULE-008 use no threshold at all.
The threshold-free legs of RULE-002 (net income negative) and RULE-004
(free cash flow negative) have no set limit, so they get no distance entry.
Distances persist with the finding (`risk_findings.threshold_distances`
JSON, migration `0009_threshold_distances`); findings stored before T10A
read back with no distances and the tile says the distance is not
available — an old distance is never back-filled or guessed.


## RM-07 evaluation states (2026-12-23)

Every finding carries an explicit status — `triggered`,
`not_triggered`, `insufficient_data`, `not_configured`,
`not_applicable`, `data_quality`, or `cannot_judge` — plus period type
and duration kind. Missing data is never favourable: if no leg fires
but a leg could not be judged, the finding is `insufficient_data`, not
a clean pass. Boundary equality never fires a below-minimum or
above-maximum leg; negative net income / free cash flow fire only
below zero.

- Thresholds were null under D103 until 2026-12-24, when the seven
  project-defined screening values were activated internally
  (`threshold_version: 1.0.0-project-defined`; final table, sector
  handling and golden-company sensitivity in
  `docs/decisions/D103_RISK_THRESHOLDS.md`).
  `config/risk_rules.yaml` carries per-rule `enabled`, sector
  applicability, and per-threshold unit/source; values are
  range-checked (margin thresholds are ratios in [-1, 1], so a percent
  written by mistake is a config error). A null threshold remains the
  explicit `not_configured` state. Test-only threshold sets are
  labelled `test_only` in Evidence.
- **RULE-003** fires threshold-free on negative or zero shareholders'
  equity: debt-to-equity is not meaningful there and must never pass a
  maximum check as a negative ratio.
- **RULE-005** counts margin falls only across immediately consecutive
  computed periods; a missing filing or uncomputed margin breaks the
  run instead of bridging it.
- **RULE-006/007** need consecutive periods, matching period type and
  currency, and standalone (non-cumulative) flows; otherwise
  `insufficient_data` with the reason named. RULE-007's revenue-vs-cash
  and receivables-growth legs are judged independently — missing
  receivables never suppresses the cash leg.
- **RULE-008** separates data quality from financial risk: a disabled
  price provider (`price.provider=none`, the shipped default) or
  missing credentials is `not_configured`, not corrupt data and not a
  risk finding. Unavailable, stale, invalid or corrupt inputs fire as
  `data_quality`. Metrics are matched by metric + period end + period
  type + duration kind from one calculation run.
- **Peers (FR-7/FR-8):** `config/peers.yaml` holds `min_peers` (3,
  provisional D22) and the comparison version. Eligibility is per peer:
  one peer lacking data or with incompatible period/duration/unit/
  currency/formula version/quote date is excluded with a reason; the
  median runs over eligible peers only and the minimum is never
  silently reduced. Dimensionless ratios are not rejected for statement
  currency; monetary metrics in different currencies are
  `not_comparable` and no FX rate is invented. Unknown-sector peers are
  excluded and never suggested to each other. Median and range only —
  no ranking, no best company.
