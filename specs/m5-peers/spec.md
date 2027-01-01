# Spec: Peer comparison engine
Objective: O5   Module: M5   Status: draft

## Purpose
Compare a company with its peers by median and range only, never ranking
(FR-7, FR-8). Suggest peers from the target company's relevant sector, which
the caller may accept or change. Every comparison carries its values, median,
range, position against the median, and its Evidence record (FR-9).

## Requirements

- **M5-01 (FR-7, D1):** Peer suggestion. `suggest_peers` lists companies
  whose stored `sector` equals the target company's sector, excluding the
  target itself, ordered by `company_id` ascending (deterministic, no
  ordering by any metric or value). It reads stored companies only — it never
  invents a company and never fetches from the internet. When the sector
  holds fewer companies than the minimum (M5-03), the suggestion returns
  the companies that exist (possibly none); it never pads the list.
- **M5-02 (FR-7, D1):** Caller-supplied peers. `compare_peers` uses the peer
  list the caller supplies, not the suggestion. The caller may pass the
  suggested list unchanged or a different list. A peer id that names no
  stored company raises `not_found` (404); the target in its own peer list
  and a repeated peer id raise `validation_error` (422). Both checks happen
  before any metric is loaded, so a load failure is never misreported as
  404 (Step 6 lesson 2).
- **M5-03 (FR-8, D2):** Minimum peers for a meaningful median.
  `MIN_PEERS = 3` — the smallest peer set whose median is a middle value
  rather than the average of two values or a single value.
  `TODO(supervisor)`: confirm 3 is the right minimum. Below the minimum,
  every metric reports `insufficient_peers` with a reason naming the count
  supplied and the minimum; no median is computed from too few values.
- **M5-04 (FR-8):** Compared metric set. Every metric in the M3 catalogue
  (26 metrics, MET-001–MET-026, names in `config/metrics.yaml`) is compared
  for the target's latest period. M5 reads every metric value through the
  M3 API (`calculate_metrics`); M5 never calculates a metric itself and
  never reads a metric formula. A comparison has one
  `PeerMetricComparison` per catalogue metric, in catalogue order.
- **M5-05 (FR-8):** Median and range. For each metric, the peer median is
  the middle peer value (odd peer count) or the mean of the two middle
  peer values (even peer count); the range is the peer minimum and maximum.
  The result shows the peer values, the median, the range, the difference
  (target value minus peer median), and the target position
  (`above_median` / `below_median` / `at_median`). The difference and the
  target value are recorded in the metric's Evidence inputs (the Step 1
  `PeerMetricComparison` contract carries no target-value or difference
  field). No rank, no ordering of companies by value, and no "best company"
  appears anywhere in the result, the API, or the stored rows.
- **M5-06 (FR-8, D4):** 'Not comparable'. A metric reports
  `not_comparable` with a reason naming the metric and the cause when its
  M3 status is not `computed` for the target or for any peer (a
  `not_applicable` status — for example a sector-excluded metric — or
  `insufficient_data`), or when the metric definition differs between the
  companies. M3 already encodes a sector exclusion as `not_applicable`,
  so the status check covers it; no separate definition table is kept.
  A `not_comparable` metric carries no median, no range, and no position
  other than `not_comparable`. Check order per metric: target unavailable
  → `not_comparable`; peer count below the minimum → `insufficient_peers`;
  any peer unavailable → `not_comparable`.
- **M5-07 (FR-8, D3):** Period matching and date flags. The comparison
  anchors on one period type: an explicit `period_type`
  (`annual`/`quarterly`) is honoured for target and peers, and
  unspecified prefers the target's latest annual statement whenever one
  exists, so a later quarterly slice never collapses an annual peer
  comparison (falling back to the latest statement only for a company
  with no annual data). Each peer is matched within that period type:
  the same `period_end` where it has a result for that metric, otherwise
  its latest available period of that type (previous-available reading —
  the same reading as D21 for M4; a gap does not break the match). A peer
  with no result of the anchored type is excluded with the period-type
  reason named; annual and quarterly results never mix, including when
  they share one period-end date (`MetricResult` carries period type and
  duration kind). `TODO(supervisor)`: confirm the previous-available
  reading (D21). `fiscal_year_mismatch_flagged` is set on a metric
  comparison when any peer's fiscal year-end month differs from the
  target's, or its matched `period_end` differs from the target's, or its
  market-data date differs from the target's. The market-data date is the
  latest valid price-bar trade date on or before the company's matched
  period end (read through the M2 API); no stored price bar means no
  market-data date and the flag is set.
- **M5-08 (FR-8, FR-9):** Evidence. Every `PeerMetricComparison` carries
  an `Evidence` record (output label `system_calculated`, version
  `1.0.0`): source and filing/field from the target metric's Evidence,
  formula `median and range of peer values (FR-8)`, inputs naming the
  target value, the target and peer period ends, the peer values, the
  peer count, the difference, and the fiscal year-end months, result
  naming the median (or the status when there is none).
- **M5-09 (FR-22, D5, D6):** Public API and persistence. The engine is
  exposed only through `m5_peers/api.py` — `suggest_peers`,
  `compare_peers`, `compare_and_persist_peers`, `list_latest_comparison`
  — plus versioned HTTP endpoints under `/api/v1/peers`. A comparison is
  persisted as `PeerComparison` rows in the Step 1 `peer_comparisons`
  table (no new migration); a new run writes new rows under a new
  snapshot id (the comparison id), never an edit. Read-back selects the
  latest snapshot holding peer rows (EXISTS pattern, as M3/M4 do), so a
  later M3/M4 run never hides the latest comparison and vice versa.
- **M5-10 (FR-3, FR-4):** Validated-only input gate. Metrics come only
  from the M3 API (`calculate_metrics`, which reads validated rows only);
  sectors and price bars come only from the M2 API (`get_company`,
  `list_valid_price_bars`). An invalid or unvalidated row is refused,
  never compared from. A company with no validated statements has no
  period to compare at and raises `insufficient_data` (422).
- **M5-11 (NFR-7):** Coverage. Statement coverage of the peer engine is
  at least 80%. No LLM calls, no real price fetching, no Yahoo Finance
  anywhere in this step. Prices come only from stored `PriceBar` rows
  (fake adapter in M1, provider TBD).

## Acceptance criteria

- **FR-7 / Suggestion (M5-01):** GIVEN a company with a sector WHEN peers
  are suggested THEN the suggestion lists companies from that sector only,
  excludes the target, is ordered by company id, and names no invented
  company; GIVEN a sector with fewer companies than the minimum THEN the
  suggestion returns only the companies that exist.
- **FR-7 / Caller list (M5-02):** GIVEN the caller supplies its own peer
  list WHEN compared THEN the caller's list is used, not the suggestion;
  GIVEN an unknown peer id WHEN compared THEN the error is `not_found`;
  GIVEN the target in its own peer list, or a repeated peer id, WHEN
  compared THEN the error is `validation_error`; GIVEN an unknown peer id
  AND a load failure WHEN compared THEN the unknown id is reported, never
  a load error as 404.
- **FR-8 / Median and range (M5-04, M5-05):** GIVEN a target and at least
  3 peers with computed values for a metric WHEN compared THEN the result
  shows the peer values, the peer median and range (min/max), the
  difference, and whether the target is above, below or at the median;
  GIVEN an even peer count THEN the median is the mean of the two middle
  values; GIVEN an odd peer count THEN the median is the middle value.
- **FR-8 / No ranking (M5-05):** GIVEN any comparison WHEN inspected THEN
  it contains no rank, no ordering of companies by value, and no "best
  company" — the M5 invariant test proves this.
- **FR-8 / Not comparable (M5-06):** GIVEN a metric that is
  `not_applicable` or `insufficient_data` for the target or a peer WHEN
  compared THEN that metric reports `not_comparable` with a reason naming
  the metric and the cause, and carries no median or range.
- **FR-8 / Insufficient peers (M5-03):** GIVEN fewer than 3 peers WHEN
  compared THEN every metric reports `insufficient_peers` with a reason
  naming the count, never a median from too few values.
- **FR-8 / Date flags (M5-07):** GIVEN a peer whose fiscal year-end month,
  matched period end, or market-data date differs from the target's WHEN
  compared THEN the mismatch is flagged on that peer's comparison.
- **FR-9 / Evidence (M5-08):** GIVEN any comparison WHEN inspected THEN
  every metric comparison carries its Evidence record (inputs, periods,
  result) with output label `system_calculated`.
- **Fail closed (M5-10):** GIVEN a peer with a missing input WHEN compared
  THEN it reports "not available" / "insufficient data" with a reason,
  never a guessed number; GIVEN an invalid (unvalidated) row WHEN M5 is
  asked to use it THEN it is refused; GIVEN a company with no validated
  statements WHEN compared THEN the error is `insufficient_data`.
- **Persistence (M5-09):** GIVEN a comparison run WHEN persisted and read
  back THEN the read-back equals the run (same values, median, range,
  position, flags); GIVEN an M3 or M4 run after a peer run (and vice versa)
  WHEN each module reads back its latest THEN neither run hides the
  other's latest.
- **No invented data (M5-11):** GIVEN the test suite WHEN inspected THEN
  every fixture is either clearly synthetic ("TEST") or a real filing value
  with its source recorded; no test calls the internet or a real LLM.
- **Quality bar:** `make check` exits 0 with zero warnings; backend pytest
  shows the new tests passing with the old 266 still green; `gitleaks
  detect` clean; no banned wording ("US only" etc.) anywhere new.

## Inputs and outputs (link to contracts)
Inputs: metric results (M3 `calculate_metrics`), companies and sectors
(M2 `get_company`), valid price bars (M2 `list_valid_price_bars`).
Outputs: `PeerComparison` / `PeerMetricComparison` / `PeerValue`
(`backend/app/contracts/peers.py`, contract `1.0.0`); persisted rows in the
Step 1 `peer_comparisons` table. `peer_values` lists the peers only; the
target value and the difference live in the Evidence inputs (M5-05).

## Out of scope
Report builder (Step 8 / M6), verifier/assistant (Steps 9–10 / M7–M8), UI
(Step 11 / M9), evaluation (Step 12 / M10), LLM calls, price provider
selection or fetching, changing metric formulas or risk rules, inventing
peer companies or peer values, ranking or "best company" in any form, or
real-company seed data beyond the test fixtures.

## Open questions
- D22 (handover list, section D): confirm the minimum peer count of 3
  (M5-03). `TODO(supervisor)`.
- D21 (already open from Step 6): confirm the previous-available gap
  reading also used for peer period matching (M5-07). `TODO(supervisor)`.
- D14 (already open from Step 6): period-type-blind matching by
  `period_end` only (M5-07).
- See `docs/01-requirements/srs.md` section 5 and
  `docs/00-charter/understanding.md`.
