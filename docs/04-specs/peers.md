---
id: DOC-PEERS-SPEC
title: Peer Comparison Engine Specification (M5)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-09
---

# Peer Comparison Engine Specification (FR-7, FR-8, O5)

> Living specification for Step 7 (`M5`). Source spec: `specs/m5-peers/spec.md`.
> Rule source: FR-7 and FR-8 in `docs/01-requirements/srs.md` — the only rule
> source. No comparison is implemented unless the SRS asks for it.

## 1. Peer suggestion (D1, FR-7)

`suggest_peers` lists companies whose stored `sector` equals the target
company's sector, excluding the target itself, ordered by `company_id`
ascending (deterministic, no ordering by any metric or value). It reads
stored companies only — it never invents a company and never fetches from
the internet. When the sector holds fewer companies than the minimum, the
suggestion returns the companies that exist (possibly none); it never pads
the list. `compare_peers` uses the peer list the caller supplies, not the
suggestion: the caller may pass the suggested list unchanged or a different
list. A peer id that names no stored company raises `not_found` (404); the
target in its own peer list and a repeated peer id raise `validation_error`
(422). Both checks happen before any metric is loaded, so a load failure is
never misreported as 404 (Step 6 lesson 2).

## 2. Compared metric set (FR-8)

Every metric in the M3 catalogue (26 metrics, MET-001–MET-026, names in
`config/metrics.yaml`) is compared for the target's latest period. M5 reads
every metric value through the M3 API (`calculate_metrics`); M5 never
calculates a metric itself and never reads a metric formula. A comparison
has one `PeerMetricComparison` per catalogue metric, in catalogue order.

## 3. Median and range (FR-8)

For each metric, the peer median is the middle peer value (odd peer count)
or the mean of the two middle peer values (even peer count); the range is
the peer minimum and maximum. The result shows the peer values, the median,
the range, the difference (target value minus peer median), and the target
position (`above_median` / `below_median` / `at_median`). The difference
and the target value are recorded in the metric's Evidence inputs (the
Step 1 `PeerMetricComparison` contract carries no target-value or
difference field). No rank, no ordering of companies by value, and no "best
company" appears anywhere in the result, the API, or the stored rows — the
M5 invariant test proves this.

## 4. Minimum peers (D2, FR-8)

`MIN_PEERS = 3` — the smallest peer set whose median is a middle value
rather than the average of two values or a single value.
`TODO(supervisor)`: confirm 3 is the right minimum (D22). Below the
minimum, every metric reports `insufficient_peers` with a reason naming the
count supplied and the minimum; no median is computed from too few values.

## 5. 'Not comparable' (D4, FR-8)

A metric reports `not_comparable` with a reason naming the metric and the
cause when its M3 status is not `computed` for the target or for any peer
(a `not_applicable` status — for example a sector-excluded metric — or
`insufficient_data`), or when the metric definition differs between the
companies. M3 already encodes a sector exclusion as `not_applicable`, so
the status check covers it; no separate definition table is kept. A
`not_comparable` metric carries no median, no range, and no position other
than `not_comparable`. Check order per metric: target unavailable →
`not_comparable`; peer count below the minimum → `insufficient_peers`; any
peer unavailable → `not_comparable`.

## 6. Period matching and date flags (D3, FR-8)

The target is compared at its latest `period_end` (latest period type only,
as M4 does — annual and quarterly periods never mix). Each peer is matched
on the same `period_end` where it has a result for that metric, otherwise
on its latest available period for that metric (previous-available reading
— the same reading as D21 for M4; a gap does not break the match).
`TODO(supervisor)`: confirm the previous-available reading (D21).
`fiscal_year_mismatch_flagged` is set on a metric comparison when any
peer's fiscal year-end month differs from the target's, or its matched
`period_end` differs from the target's, or its market-data date differs
from the target's. The market-data date is the latest valid price-bar trade
date on or before the company's matched period end (read through the M2
API); no stored price bar means no market-data date and the flag is set.
Matching is by `period_end` only: as in M4 (D14), annual and quarterly
filings sharing one period-end date are not distinguished, because
`MetricResult` carries no period type.

## 7. Validated-only input gate (FR-3, FR-4)

Metrics come only from the M3 API (`calculate_metrics`, which reads
validated rows only); sectors and price bars come only from the M2 API
(`get_company`, `list_valid_price_bars`). An invalid or unvalidated row is
refused, never compared from. A company with no validated statements has no
period to compare at and raises `insufficient_data` (422). A peer with no
metric result at all is refused the same way, before the comparison is
built, so the domain never has to invent a period.

## 8. Comparison and evidence (FR-9)

Every `PeerMetricComparison` carries an `Evidence` record (output label
`system_calculated`, version `1.0.0`): source and filing/field from the
target metric's Evidence, formula `median and range of peer values (FR-8)`,
inputs naming the target value, the target and peer period ends, the peer
values, the peer count, the difference, and the fiscal year-end months,
result naming the median (or the status when there is none).

## 9. Persistence (D5)

M5 writes `PeerMetricComparison` rows through its repository (the Step 1
`peer_comparisons` table, inserts only, under a new snapshot id — the
comparison id); a comparison is never recalculated in place — a new run
writes new rows. No new migration was needed. Read-back selects the latest
snapshot holding peer rows (EXISTS pattern, as M3/M4 do), so a later M3/M4
run never hides the latest comparison and vice versa (interleave test).

## 10. Public API (D6, FR-22)

`m5_peers/api.py` only: `suggest_peers` (sector peers for a company),
`compare_peers` (target + peer list → comparison, no persistence),
`compare_and_persist_peers` (compare + persist under a new snapshot id),
`list_latest_comparison`. HTTP endpoints under `/api/v1/peers`:
`GET /companies/{company_id}/suggestions`,
`POST /companies/{company_id}` (201, body `{"peer_company_ids": [...]}`),
`GET /companies/{company_id}`. No other module imports the domain. M5
never imports M4 and M4 never imports M5 (the `m4-m5-independence`
contract).
