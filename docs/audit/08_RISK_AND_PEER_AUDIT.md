# 08 — Risk & Peer Analysis Audit

## Risk Rules (`m4_risk`, `config/risk_rules.yaml`)
`threshold_version: "0.1.0-provisional"`. **All 7 configurable thresholds are currently `null`** (`D103`, awaiting supervisor). `thresholds.py` validates semver, finiteness, unknown keys, and `consecutive_declining_periods >= 1`, but lacks sign/range checks (allows negative `min_current_ratio` or `min_net_margin = 50`).

| Rule | Logic | Triggering Under Default `null` Config? | Verified Defects |
|---|---|---|---|
| **RULE-001** Liquidity | `CR < min` OR `QR < min` (both `null`) | Neutral | Hardcoded rule name (`AUD-048`) |
| **RULE-002** Profitability | `net_margin < min` (`null`) OR `net_income < 0` | **Yes** (via threshold-free `NI < 0` leg) | Hardcoded rule name |
| **RULE-003** Leverage | `D/E > max` OR `IC < min` (both `null`) | Neutral | **False negative (`AUD-011`):** negative equity → negative D/E passes `D/E > max` |
| **RULE-004** Free cash flow | `FCF < 0` OR `FCF_margin < min` (`null`) | **Yes** (via `FCF < 0` leg) | Uses YTD FCF when latest stmt is 10-Q (`AUD-007`) |
| **RULE-005** Margin pressure | Gross/operating margin declines `>= N` consecutive periods (`null`) | Neutral | **Gap-year bug (`AUD-009`):** `_computed_history` skips missing years, bridging gaps as consecutive; duplicated in `threshold_distance.py:100-116` |
| **RULE-006** Profit/cash divergence | `NI_now > NI_p` AND `OCF_now < OCF_p` | **Yes** (threshold-free) | YTD OCF vs 3m OCF on Q2/Q3 (`AUD-007`) |
| **RULE-007** Sales/cash divergence | `(rev up & OCF down)` OR `(rec_growth > rev_growth)` | **Yes** (threshold-free) | **Leg suppression (`AUD-010`):** missing `trade_receivables` returns `insufficient_data` before checking leg 1 (`rule_007_sales_cash_divergence.py:62-73`) |
| **RULE-008** Data quality | `not passed` OR `missing_inputs` OR `stale_inputs` OR error flag | **Yes — fires for every company!** (`AUD-028`) | Default `price.provider: none` puts `price_bars` in `missing_inputs`, causing false alarms out of the box |
| **OBS-001** Filing events (`m1`) | Feed-only `NT 10-K/Q[/A]`, `8-K[/A]` 4.01/4.02; `lookback_days: null` | Separate endpoint (not in M4) | `filing_events.py:155` rejects list-typed `items` entries (`AUD-027`); pending supervisor approval (`D102`) |

Additional M4 issues:
- `m4_risk/api.py:42-60` matches metrics to statements by `period_end` alone (collides when annual/quarterly share a date) and picks `statements[-1].period_type` (10-Q when newer than 10-K) (`AUD-028`).
- `threshold_distance.py:87` uses `ROUND_HALF_EVEN`, whereas `core/plain_format.py` uses `ROUND_HALF_UP` (`AUD-048`).

## Peer Comparison (`m5_peers`)
- **Compliance check (PASS):** Shows **median, min, max, difference, and neutral `target_position`** (`above_median` / `below_median` / `at_median` / `not_comparable`). **Zero rankings, zero "best company", zero advice.**
- **Period / quote-date flags (PASS):** `_fiscal_flag` (`comparison.py:85-95`) sets `fiscal_year_mismatch_flagged=True` if any peer differs in `fiscal_year_end_month`, `period_end`, or `price_date`.
- **Defects:**
  - `AUD-021` (P2): **No currency or unit alignment check** before computing median/min/max (breaks multi-market comparisons once PSX is added).
  - `AUD-022` (P2): `_matched_result` (`m5/api.py:121-122`) raises 422 and **aborts the entire comparison** if any peer lacks any result; `compare_one_metric` (`comparison.py:130-147`) marks the **entire metric `not_comparable`** if even 1 peer is unavailable instead of excluding that peer with a reason.
  - `AUD-029` (P2): `MIN_PEERS = 3` is hardcoded in `comparison.py:18` (Rule 10 violation).
