# Golden fixture owner review — AMZN / MSFT / NVDA expected-value changes

**Date:** 2026-12-24 · **Slice:** RM-02–RM-07 closure, slice B · **Baseline:**
`main` @ `2600d95` plus the uncommitted RM working tree (preserved; nothing
committed, pushed or deployed by this slice).

**Owner decision needed:** approve or reject the three golden-fixture
expected-value changes listed below before any commit. Golden expected files
are normally do-not-touch (`AGENTS.md`); this document is the review pack for
that decision. No expected value was changed by this slice — the changes were
made in the RM-06 working tree and are re-verified here independently.

## Method (independent recalculation)

- Inputs and prices in all three fixtures are **byte-identical** to `HEAD`
  (`periods` and `prices` compared programmatically); only `expected`
  entries and the `expected_computed_by` note differ.
- Every changed entry was recalculated from the fixture inputs with a
  scratch Decimal calculator written for this review (no production imports,
  no engine code), applying the conventions documented in
  `docs/04-specs/formulas.md`: negative/zero denominators fail closed
  (`insufficient_data`), the effective tax rate is never clamped and a rate
  outside [0, 1] (or derived from non-positive pre-tax income) makes ROIC
  `insufficient_data`, and Piotroski signal 5 is the original leverage test
  (long-term debt / average total assets falling).
- The shipped independent calculator
  (`backend/tests/golden/m3_golden_calc.py --check`) was run on all 10
  fixtures: **10/10 CHECK OK**. The golden suite passes (see evidence JSON).
- Money inputs are $ millions as reported, shares in millions, per each
  fixture's notes. Values below are rounded for reading; stored expected
  values carry full Decimal precision and the scratch recalculation matches
  them to the last stored digits (differences only beyond stored precision).

## Summary of changes

| Fixture | Entry | Old expected (HEAD) | New expected (working tree) | Cause |
|---|---|---|---|---|
| AMZN | 2022-12-31 MET-008 ROIC | computed 0.0250242103 | insufficient_data | pre-tax income −5,936 ≤ 0 |
| AMZN | 2022-12-31 MET-020 P/E | computed −316.0646583 | insufficient_data | EPS −0.2657684 ≤ 0 |
| AMZN | 2023-12-31 MET-002 NI growth | computed −12.1774431 | insufficient_data | prior NI −2,722 ≤ 0 |
| AMZN | 2023-12-31 MET-008 / MET-020 | computed, trend up | computed (same value), trend null | prior period no longer computed |
| AMZN | 2024-12-31 MET-002 | computed 0.9473459, trend up | computed (same value), trend null | prior period no longer computed |
| MSFT | 2024-06-30 MET-024 Piotroski | computed 5 | computed 6 | signal 5 definition corrected |
| NVDA | 2023-01-29 MET-008 ROIC | computed 0.1335065 | insufficient_data | tax rate −0.0447261 outside [0, 1] |
| NVDA | 2024-01-28 MET-008 | computed 0.5507149, trend down→up | computed (same value), trend null | prior period no longer computed |

No other expected entry in any of the 10 fixtures changed. Every change is a
status/trend consequence of a documented convention or the Piotroski
signal-5 correction; no computed value that stayed computed changed.

## AMZN (Amazon.com, Inc.)

Source filings per fixture: 10-K accession `0001018724-24-000008` (2022
column) and `0001018724-25-000004` (2023/2024 columns).

### 2022-12-31 MET-008 ROIC — computed → insufficient_data

Inputs: operating income 12,248; pre-tax income −5,936; income tax expense
−3,217; shareholders' equity 146,043; long-term debt 67,150; short-term debt
10,999.

- Old arithmetic: tax rate = −3,217 / −5,936 = 0.5419474394 (a tax *benefit*
  on a pre-tax *loss* read as a 54.19% rate). NOPAT = 12,248 × (1 −
  0.5419474394) = 5,610.2278. Invested capital = 146,043 + (67,150 + 10,999)
  = 224,192. ROIC = 5,610.2278 / 224,192 = **0.0250242103** — exactly the old
  expected value, so the old value was arithmetically consistent with the
  old convention.
- New: pre-tax income is not positive, so an effective tax rate is not
  meaningful; ROIC is `insufficient_data` with that reason. **Justified:**
  the 54.19% "rate" is an artefact of dividing two negatives; showing a
  positive ROIC from it misleads.

### 2022-12-31 MET-020 P/E — computed → insufficient_data

Inputs: price 84.00 (2022-12-30 close); net income −2,722; shares 10,242.

- Old arithmetic: EPS = −2,722 / 10,242 = −0.2657684046. P/E = 84.00 /
  −0.2657684046 = **−316.0646583** — exactly the old expected value.
- New: EPS is not positive, so P/E is `insufficient_data`. **Justified:** a
  negative P/E is not a meaningful multiple (it would sort as "cheaper" than
  every positive P/E).

### 2023-12-31 MET-002 net-income growth — computed → insufficient_data

Inputs: net income 2023 = 30,425; net income 2022 = −2,722.

- Old arithmetic: (30,425 − (−2,722)) / −2,722 = 33,147 / −2,722 =
  **−12.1774431** — exactly the old expected value. Note the sign: income
  improved by 33,147 yet the old figure reads as −1,217.7% "growth".
- New: prior-period net income is not positive, so growth is
  `insufficient_data`. **Justified:** the sign flip makes the old number
  actively misleading.

### Trend-only consequences (values unchanged, independently re-verified)

- 2023-12-31 MET-008 = 0.1110949405: tax rate 7,120 / 37,557 = 0.1895785073;
  NOPAT = 36,852 × (1 − 0.1895785073) = 29,865.6528; invested capital =
  201,875 + (58,314 + 8,641) = 268,830; 29,865.6528 / 268,830 = 0.1110949405.
  Trend removed because 2022 ROIC no longer computes.
- 2023-12-31 MET-020 = 51.8518658998: EPS = 30,425 / 10,383 = 2.9302706347;
  151.94 / 2.9302706347 = 51.8518658998. Trend removed (2022 P/E gone).
- 2024-12-31 MET-002 = 0.9473459326: (59,248 − 30,425) / 30,425 =
  28,823 / 30,425 = 0.9473459326. Trend removed (2023 growth gone).

## MSFT (Microsoft Corporation)

Source filings per fixture: 10-K accessions `0000950170-23-035122`
(2022/2023 columns) and `0000950170-24-087843` (2024).

### 2024-06-30 MET-024 Piotroski F-Score — 5 → 6

Only signal 5 changed definition. Old calculator: signal 5 = "long-term
debt fell in absolute terms" (42,688 < 41,990 is **false** — debt rose by
698). Corrected signal 5 (Piotroski 2000 original, `docs/04-specs/formulas.md`):
leverage = long-term debt / average total assets must fall.

- Leverage 2024 = 42,688 / ((512,163 + 411,976) / 2) = 42,688 / 462,069.5 =
  0.0923843707.
- Leverage 2023 = 41,990 / ((411,976 + 364,840) / 2) = 41,990 / 388,408 =
  0.1081079689.
- 0.0923843707 < 0.1081079689 → signal 5 **passes** under the corrected
  definition (assets grew faster than debt).

All nine signals, independently recalculated (2024 vs 2023, prior2 = 2022):

| # | Signal | Arithmetic | Result |
|---|---|---|---|
| 1 | ROA > 0 | 88,136 / 462,069.5 = 0.1907418689 | pass |
| 2 | OCF > 0 | 118,548 | pass |
| 3 | ROA rising | 0.1907418689 > 72,361 / 388,408 = 0.1863015180 | pass |
| 4 | OCF > NI | 118,548 > 88,136 | pass |
| 5 | Leverage falling | 0.0923843707 < 0.1081079689 | pass (was fail) |
| 6 | Current ratio rising | 159,734/125,286 = 1.2749549032 vs 184,257/104,149 = 1.7691672508 | fail |
| 7 | No new shares | 7,434 > 7,432 (rose by 2m) | fail |
| 8 | Gross margin rising | 171,008/245,122 = 0.6976444383 vs 146,052/211,915 = 0.6892008588 | pass |
| 9 | Asset turnover rising | 245,122/462,069.5 = 0.5304872968 vs 211,915/388,408 = 0.5455989578 | fail |

Total = 6 (signals 1, 2, 3, 4, 5, 8). **Justified:** the old absolute-debt
test is not Piotroski's signal; the catalogue example in formulas.md was
updated the same way (7 → 8) in RM-06. Signal 7 note: shares rose 7,432 →
7,434, so it fails on the reported counts; no split adjustment applies here.

## NVDA (NVIDIA Corporation)

Source filings per fixture: 10-K accessions `0001045810-23-000017`
(2022/2023 columns) and `0001045810-24-000029` (2024).

### 2023-01-29 MET-008 ROIC — computed → insufficient_data

Inputs: operating income 4,224; pre-tax income 4,181; income tax expense
−187 (a benefit); equity 22,101; long-term debt 9,703; short-term debt 1,250.

- Old arithmetic: tax rate = −187 / 4,181 = −0.0447261421. NOPAT = 4,224 ×
  (1 − (−0.0447261421)) = 4,412.9232 (NOPAT *above* EBIT). Invested capital
  = 22,101 + (9,703 + 1,250) = 33,054. ROIC = 4,412.9232 / 33,054 =
  **0.1335064810** — exactly the old expected value.
- New: the effective tax rate −0.0447261421 is outside [0, 1] and is never
  clamped, so ROIC is `insufficient_data`. **Justified:** a negative rate
  inflates NOPAT beyond operating income; clamping to 0 would invent a tax
  assumption the filing does not support.

### Trend-only consequence (value unchanged, independently re-verified)

- 2024-01-28 MET-008 = 0.5507149012: tax rate 4,058 / 33,818 = 0.1199952688;
  NOPAT = 32,972 × (1 − 0.1199952688) = 29,015.5160; invested capital =
  42,978 + (8,459 + 1,250) = 52,687; 29,015.5160 / 52,687 = 0.5507149012.
  Trend removed because 2023 ROIC no longer computes.

## Verdict

All nine changed entries (3 AMZN status, 3 AMZN trend, 1 MSFT value,
1 NVDA status, 1 NVDA trend) are **justified** by the documented RM-06
conventions and reproduce exactly under independent Decimal arithmetic from
unchanged inputs. No unjustified discrepancy was found; no expected value
was modified merely to make a test pass — in each case the old value was
arithmetically reproducible under the old convention and the change is the
convention correction itself.

**Owner action:** approve these fixture changes (and the matching
`m3_golden_calc.py` convention updates) before commit, or direct a revert of
the convention — in which case formulas.md, the engine, the calculator and
the fixtures must all revert together to stay consistent.
