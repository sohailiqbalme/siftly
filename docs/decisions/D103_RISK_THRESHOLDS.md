# D103 — Risk thresholds: final project-defined values (activated)

**Decision:** internal (Sohail, via Master Prompt v2.0), 2026-12-24.
**Status:** activated in `config/risk_rules.yaml`,
`threshold_version: "1.0.0-project-defined"`, rule status
`project_defined_screening` for RULE-001–RULE-005.
**Evidence base:** `docs/remediation/closure-d103-threshold-recommendations.md`
(recommended values, stricter alternatives, sector caveats, sources) and
`docs/decisions/FINANCIAL_DECISIONS_V1.md` (adopted values).

These seven values are **project-defined screening parameters** for this
educational system: early-warning floors/maxima that flag a figure for
explanation. They are **not regulatory requirements and not universal
"healthy company" standards**, and no finding may present them as such.
Every per-threshold `source` in config says exactly that. Existing
snapshots keep the threshold version they were judged against
(`0.1.0-provisional`); only new evaluations record
`1.0.0-project-defined`.

## Final values

| Rule | Threshold | Value | Unit | Fires when | Boundary |
|---|---|---|---|---|---|
| RULE-001 Liquidity | `min_current_ratio` | 1.2 | x | current ratio < 1.2 | exactly 1.2 passes |
| RULE-001 Liquidity | `min_quick_ratio` | 0.8 | x | quick ratio < 0.8 | exactly 0.8 passes |
| RULE-002 Profitability | `min_net_margin` | 0.02 | ratio (2%) | net margin < 0.02 | exactly 0.02 passes |
| RULE-003 Leverage | `max_debt_to_equity` | 2.0 | x | interest-bearing debt/equity > 2.0 | exactly 2.0 passes |
| RULE-003 Leverage | `min_interest_coverage` | 2.0 | x | EBIT/interest < 2.0 | exactly 2.0 passes |
| RULE-004 Free cash flow | `min_fcf_margin` | 0.02 | ratio (2%) | FCF margin < 0.02 | exactly 0.02 passes |
| RULE-005 Margin pressure | `consecutive_declining_periods` | 2 | periods | gross or operating margin falls 2 periods in a row (3 computed values) | exactly 2 falls fires; 1 fall or a flat margin does not |

Threshold-free legs are unchanged and still fire regardless of these
values: negative net income (RULE-002), non-positive shareholders'
equity (RULE-003), negative free cash flow (RULE-004), and the
directional/data-quality rules RULE-006/007/008. Missing metrics remain
`insufficient_data`, never favourable. A threshold set back to null in
config returns that leg to the explicit `not_configured` state.

No value was adjusted from the closure recommendations: the sensitivity
check below found no indefensible value, only the documented
false-positive trade-offs, which are accepted and recorded here.

## Sector applicability (Financials)

Canonical sector name is `Financials` (`config/sic_sectors.yaml`).
`applicable_sectors` in the engine is a **rule-level allow-list** (there
is no per-leg sector switch), so RULE-001, RULE-003 and RULE-004 list
every canonical sector except Financials —
`[Technology, Health Care, Consumer Discretionary, Industrials, Unknown]`
— because current/quick ratios, interest-bearing debt-to-equity,
interest coverage and FCF margin are not meaningful constructs for
banks/financial firms. A Financials company gets an explicit
`not_applicable` finding for those three rules, never a silent pass.
`Unknown` stays listed so an unclassified company is still judged
rather than skipped; a future canonical sector must be added to these
lists deliberately or the three rules will not apply to it.
RULE-002/005/006/007/008 apply to every sector (`["*"]`), Financials
included.

**Known deviation, recorded honestly:** because exclusion is rule-level,
the threshold-free legs inside RULE-003 (non-positive equity) and
RULE-004 (negative FCF) also do not evaluate for Financials, whereas
`FINANCIAL_DECISIONS_V1.md` describes exclusion of the threshold legs
only with threshold-free legs still evaluating. Per-leg exclusion is
not safely supportable in the current engine without a config-schema
plus rule/distance change, so it was not improvised in this activation
slice. If per-leg behaviour is wanted, it is a separate reviewed change
(schema key for threshold-leg sectors, RULE-003/004 leg handling, and
threshold-distance suppression for excluded legs).

## Sensitivity check on the golden companies (2026-12-24)

Method: for each threshold leg, every computed value in the 10 golden
fixtures (`backend/tests/fixtures/m3_golden/`, AAPL, AMZN, BAC, CAT, GE,
GOOGL, JNJ, JPM, MSFT, NVDA; up to 3 annual periods each) was compared
against the activated value. This is a sanity check on large listed
companies, not a calibration sample.

| Leg | Computed values | Would fire | Where |
|---|---|---|---|
| Current ratio < 1.2 | 24 | 11 | AAPL 3/3 yrs (0.87–0.99), AMZN 3/3 (0.94–1.06), JNJ 3/3 (0.99–1.16), GE 2/3 (1.09–1.18) |
| Quick ratio < 0.8 | 21 | 1 | AMZN 2022 (0.72) |
| Net margin < 0.02 | 30 | 2 | AMZN 2022 (−0.5%, also negative-income leg), GE 2022 (1.2%) |
| Debt/equity > 2.0 | 30 | 2 | AAPL 2022 (2.37, buyback-shrunk equity), CAT 2022 (2.33) |
| Interest coverage < 2.0 | 15 | 0 | — |
| FCF margin < 0.02 | 24 | 1 | AMZN 2022 (−3.3%, also negative-FCF leg) |
| RULE-005, 2 consecutive margin falls | 10 companies | 0 | no golden company has 2 consecutive gross/operating margin falls in its 3 periods |

Reading: six of seven legs fire rarely on sound large companies, which
is the intended early-warning behaviour. The current-ratio floor is the
exception: 1.2 flags AAPL/AMZN/JNJ in every golden year. That is the
documented caveat, not a surprise — deferred revenue in current
liabilities (software/platforms), fast inventory turnover (retail) and
buyback/dividend balance-sheet management depress the current ratio
without short-term cash risk. The value is kept at the recommended 1.2
because (a) it is labelled a screening flag for explanation, not a
distress verdict, (b) lowering it toward 1.0 to spare these names would
weaken the flag exactly where current liabilities approach current
assets, and (c) sector-specific liquidity floors are the honest fix and
are a future config change, not a value tweak. Anyone reading a
RULE-001 finding on a platform/retail/health-care name should read it
with this paragraph. BAC/JPM (Financials) have no computed
current/quick ratios in the fixtures at all, which supports excluding
Financials from RULE-001/003/004 rather than judging them on
not-meaningful constructs.

## D102 (bundled activation)

OBS-001 filing-event observation: `lookback_days: 365`,
`version: "1.0.0-internal"`, `status: internal_decided` in the same
config file (see `docs/decisions/D102_FILING_OBSERVATIONS.md`). Wording
stays neutral and dated: an event is filing evidence with a link, never
labelled distress or fraud, and OBS-001 remains an observation, not a
ninth risk rule, with no score.

## Verification

- Boundary tests with the shipped config (equality never fires on any
  of the six ratio/margin legs; one step past fires; RULE-005 exactly
  2 falls fires, 1 does not; Financials `not_applicable` on
  RULE-001/003/004 while Unknown is judged):
  `backend/tests/unit/test_financial_closure.py`.
- Shipped values/version/sector lists pinned:
  `backend/tests/unit/m4_risk/test_thresholds.py`,
  `backend/tests/integration/test_m4_risk_flow.py` (findings record
  `1.0.0-project-defined`, real threshold distances).
- Benchmark re-run offline after activation: 62/62 automatic and strict
  pass, 0 unsupported numbers (answers unchanged except run date).
