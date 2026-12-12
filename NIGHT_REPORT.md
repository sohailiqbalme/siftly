# Night Report — autonomous night run (branch `night-run-1`)

Base: tag `before-night-run` at `9d83119`. Nothing is pushed. Every number
below comes from a command run during the task; logs are saved under
`docs/05-quality/`. Synthetic test data is labelled synthetic and
unverified against a filing.

## T1 — Metric coverage within D9(b): DONE (partial by design)

Status: **done** for alternate same-line tags; **partial** overall because
every golden insufficient cell needs a derivation or a line the filing does
not report, which D9(b) forbids — those are listed for the team below, not
implemented. Price metrics were left alone (key-blocked).

### What was found

Golden fixtures (10 companies x 3 periods x 26 metrics = 780 cells), counted
from `backend/tests/fixtures/m3_golden/*.json` by script:

- computed 544, `insufficient_data` 218, `not_applicable` 18.
- Insufficient by cause: prior-period / three-period fixture window 80,
  missing `operating_income` 51, `gross_profit` 22, `current_assets` 14,
  `capital_expenditure` 12, `depreciation_and_amortisation` 9,
  `trade_receivables` 8, `inventory` 7, `cost_of_goods_sold` 6,
  `interest_expense` 3, `retained_earnings` 3, `dividends_per_share` 3.
  (The inventory/receivables cells are first-period average inputs: the
  companies report the line, the fixture window has no prior period.)
- Classification: **zero** golden cells are class (a) alternate-tag fixes.
  The fixture notes state the line is not reported (gross profit for
  AMZN/CAT/GE/GOOGL/BAC/JPM, operating income for JNJ/GE/BAC/JPM, bank
  current assets/COGS/capex for BAC/JPM, clean D&A for MSFT/GOOGL/AMZN,
  separate interest expense for AAPL, separate retained earnings for JNJ,
  any dividend for AMZN) or the cell needs a prior period the fixture does
  not carry. Filling any of them would derive a line, breaking D9(b).
- Live-ingestion gaps that ARE class (a): `dividends_paid` had no XBRL
  mapping at all (MET-023 fallback could never fire from EDGAR data);
  `CostOfGoodsSold` was unmapped; the parser read the `ifrs-full` taxonomy
  but only under US-GAAP tag names, so IFRS same-line tags never matched;
  any of USD/shares/USD-per-share/pure units could fill any item; and the
  first fact for a period end won regardless of duration (a quarter flow
  could fill an annual statement).

### Every insufficient golden cell (company, period, metrics)

```
AAPL 2022-09-24 insufficient 10 MET-001(missing prior-period statement); MET-002(missing prior-period statement); MET-006(missing prior-period statement); MET-007(missing prior-period statement); MET-013(missing input 'interest_expense'); MET-017(missing prior-period statement); MET-018(missing input 'inventory'); MET-019(missing input 'trade_receivables'); MET-024(Piotroski F-Score needs three periods); MET-026(missing prior-period statement) | NA []
AAPL 2023-09-30 insufficient 2 MET-013(missing input 'interest_expense'); MET-024(Piotroski F-Score needs three periods) | NA []
AAPL 2024-09-28 insufficient 1 MET-013(missing input 'interest_expense') | NA []
AMZN 2022-12-31 insufficient 12 MET-001(missing prior-period statement for MET-001); MET-002(missing prior-period statement for MET-002); MET-003(missing input 'gross_profit' for MET-003); MET-006(missing prior-period statement for MET-006); MET-007(missing prior-period statement for MET-007); MET-017(missing prior-period statement for MET-017); MET-018(missing input 'inventory' for MET-018); MET-019(missing input 'trade_receivables' for MET-019); MET-022(missing input 'depreciation_and_amortisation' for MET-022); MET-023(missing input 'dividends_per_share' (or dividends_paid / shares_outstanding) for MET-023); MET-024(missing prior-period statement for MET-024); MET-026(missing prior-period statement for MET-026) | NA []
AMZN 2023-12-31 insufficient 4 MET-003(missing input 'gross_profit' for MET-003); MET-022(missing input 'depreciation_and_amortisation' for MET-022); MET-023(missing input 'dividends_per_share' (or dividends_paid / shares_outstanding) for MET-023); MET-024(Piotroski F-Score needs three periods for MET-024) | NA []
AMZN 2024-12-31 insufficient 4 MET-003(missing input 'gross_profit' for MET-003); MET-022(missing input 'depreciation_and_amortisation' for MET-022); MET-023(missing input 'dividends_per_share' (or dividends_paid / shares_outstanding) for MET-023); MET-024(missing input 'gross_profit' for MET-024) | NA []
BAC 2022-12-31 insufficient 17 MET-001(missing prior-period statement for MET-001); MET-002(missing prior-period statement for MET-002); MET-003(missing input 'gross_profit' for MET-003); MET-004(missing input 'operating_income' for MET-004); MET-006(missing prior-period statement for MET-006); MET-007(missing prior-period statement for MET-007); MET-008(missing input 'operating_income' for MET-008); MET-009(missing input 'current_assets' for MET-009); MET-010(missing input 'current_assets' for MET-010); MET-013(missing input 'operating_income' for MET-013); MET-015(missing input 'capital_expenditure' for MET-015); MET-016(missing input 'capital_expenditure' for MET-016); MET-017(missing prior-period statement for MET-017); MET-018(missing input 'cost_of_goods_sold' for MET-018); MET-022(missing input 'operating_income' for MET-022); MET-024(missing prior-period statement for MET-024); MET-026(missing prior-period statement for MET-026) | NA ['MET-019', 'MET-025']
BAC 2023-12-31 insufficient 11 MET-003(missing input 'gross_profit' for MET-003); MET-004(missing input 'operating_income' for MET-004); MET-008(missing input 'operating_income' for MET-008); MET-009(missing input 'current_assets' for MET-009); MET-010(missing input 'current_assets' for MET-010); MET-013(missing input 'operating_income' for MET-013); MET-015(missing input 'capital_expenditure' for MET-015); MET-016(missing input 'capital_expenditure' for MET-016); MET-018(missing input 'cost_of_goods_sold' for MET-018); MET-022(missing input 'operating_income' for MET-022); MET-024(Piotroski F-Score needs three periods for MET-024) | NA ['MET-019', 'MET-025']
BAC 2024-12-31 insufficient 11 MET-003(missing input 'gross_profit' for MET-003); MET-004(missing input 'operating_income' for MET-004); MET-008(missing input 'operating_income' for MET-008); MET-009(missing input 'current_assets' for MET-009); MET-010(missing input 'current_assets' for MET-010); MET-013(missing input 'operating_income' for MET-013); MET-015(missing input 'capital_expenditure' for MET-015); MET-016(missing input 'capital_expenditure' for MET-016); MET-018(missing input 'cost_of_goods_sold' for MET-018); MET-022(missing input 'operating_income' for MET-022); MET-024(missing input 'current_assets' for MET-024) | NA ['MET-019', 'MET-025']
CAT 2022-12-31 insufficient 10 MET-001(missing prior-period statement for MET-001); MET-002(missing prior-period statement for MET-002); MET-003(missing input 'gross_profit' for MET-003); MET-006(missing prior-period statement for MET-006); MET-007(missing prior-period statement for MET-007); MET-017(missing prior-period statement for MET-017); MET-018(missing input 'inventory' for MET-018); MET-019(missing input 'trade_receivables' for MET-019); MET-024(missing prior-period statement for MET-024); MET-026(missing prior-period statement for MET-026) | NA []
CAT 2023-12-31 insufficient 2 MET-003(missing input 'gross_profit' for MET-003); MET-024(Piotroski F-Score needs three periods for MET-024) | NA []
CAT 2024-12-31 insufficient 2 MET-003(missing input 'gross_profit' for MET-003); MET-024(missing input 'gross_profit' for MET-024) | NA []
GE 2022-12-31 insufficient 15 MET-001(missing prior-period statement for MET-001); MET-002(missing prior-period statement for MET-002); MET-003(missing input 'gross_profit' for MET-003); MET-004(missing input 'operating_income' for MET-004); MET-006(missing prior-period statement for MET-006); MET-007(missing prior-period statement for MET-007); MET-008(missing input 'operating_income' for MET-008); MET-013(missing input 'operating_income' for MET-013); MET-017(missing prior-period statement for MET-017); MET-018(missing input 'inventory' for MET-018); MET-019(missing input 'trade_receivables' for MET-019); MET-022(missing input 'operating_income' for MET-022); MET-024(missing prior-period statement for MET-024); MET-025(missing input 'operating_income' for MET-025); MET-026(missing prior-period statement for MET-026) | NA []
GE 2023-12-31 insufficient 7 MET-003(missing input 'gross_profit' for MET-003); MET-004(missing input 'operating_income' for MET-004); MET-008(missing input 'operating_income' for MET-008); MET-013(missing input 'operating_income' for MET-013); MET-022(missing input 'operating_income' for MET-022); MET-024(Piotroski F-Score needs three periods for MET-024); MET-025(missing input 'operating_income' for MET-025) | NA []
GE 2024-12-31 insufficient 7 MET-003(missing input 'gross_profit' for MET-003); MET-004(missing input 'operating_income' for MET-004); MET-008(missing input 'operating_income' for MET-008); MET-013(missing input 'operating_income' for MET-013); MET-022(missing input 'operating_income' for MET-022); MET-024(missing input 'gross_profit' for MET-024); MET-025(missing input 'operating_income' for MET-025) | NA []
GOOGL 2022-12-31 insufficient 10 MET-001(missing prior-period statement for MET-001); MET-002(missing prior-period statement for MET-002); MET-003(missing input 'gross_profit' for MET-003); MET-006(missing prior-period statement for MET-006); MET-007(missing prior-period statement for MET-007); MET-017(missing prior-period statement for MET-017); MET-019(missing input 'trade_receivables' for MET-019); MET-022(missing input 'depreciation_and_amortisation' for MET-022); MET-024(missing prior-period statement for MET-024); MET-026(missing prior-period statement for MET-026) | NA ['MET-010', 'MET-018']
GOOGL 2023-12-31 insufficient 3 MET-003(missing input 'gross_profit' for MET-003); MET-022(missing input 'depreciation_and_amortisation' for MET-022); MET-024(Piotroski F-Score needs three periods for MET-024) | NA ['MET-010', 'MET-018']
GOOGL 2024-12-31 insufficient 3 MET-003(missing input 'gross_profit' for MET-003); MET-022(missing input 'depreciation_and_amortisation' for MET-022); MET-024(missing input 'gross_profit' for MET-024) | NA ['MET-010', 'MET-018']
JNJ 2023-01-01 insufficient 14 MET-001(missing prior-period statement for MET-001); MET-002(missing prior-period statement for MET-002); MET-004(missing input 'operating_income' for MET-004); MET-006(missing prior-period statement for MET-006); MET-007(missing prior-period statement for MET-007); MET-008(missing input 'operating_income' for MET-008); MET-013(missing input 'operating_income' for MET-013); MET-017(missing prior-period statement for MET-017); MET-018(missing input 'inventory' for MET-018); MET-019(missing input 'trade_receivables' for MET-019); MET-022(missing input 'operating_income' for MET-022); MET-024(missing prior-period statement for MET-024); MET-025(missing input 'retained_earnings' for MET-025); MET-026(missing prior-period statement for MET-026) | NA []
JNJ 2023-12-31 insufficient 6 MET-004(missing input 'operating_income' for MET-004); MET-008(missing input 'operating_income' for MET-008); MET-013(missing input 'operating_income' for MET-013); MET-022(missing input 'operating_income' for MET-022); MET-024(Piotroski F-Score needs three periods for MET-024); MET-025(missing input 'retained_earnings' for MET-025) | NA []
JNJ 2024-12-29 insufficient 5 MET-004(missing input 'operating_income' for MET-004); MET-008(missing input 'operating_income' for MET-008); MET-013(missing input 'operating_income' for MET-013); MET-022(missing input 'operating_income' for MET-022); MET-025(missing input 'retained_earnings' for MET-025) | NA []
JPM 2022-12-31 insufficient 17 MET-001(missing prior-period statement for MET-001); MET-002(missing prior-period statement for MET-002); MET-003(missing input 'gross_profit' for MET-003); MET-004(missing input 'operating_income' for MET-004); MET-006(missing prior-period statement for MET-006); MET-007(missing prior-period statement for MET-007); MET-008(missing input 'operating_income' for MET-008); MET-009(missing input 'current_assets' for MET-009); MET-010(missing input 'current_assets' for MET-010); MET-013(missing input 'operating_income' for MET-013); MET-015(missing input 'capital_expenditure' for MET-015); MET-016(missing input 'capital_expenditure' for MET-016); MET-017(missing prior-period statement for MET-017); MET-018(missing input 'cost_of_goods_sold' for MET-018); MET-022(missing input 'operating_income' for MET-022); MET-024(missing prior-period statement for MET-024); MET-026(missing prior-period statement for MET-026) | NA ['MET-019', 'MET-025']
JPM 2023-12-31 insufficient 11 MET-003(missing input 'gross_profit' for MET-003); MET-004(missing input 'operating_income' for MET-004); MET-008(missing input 'operating_income' for MET-008); MET-009(missing input 'current_assets' for MET-009); MET-010(missing input 'current_assets' for MET-010); MET-013(missing input 'operating_income' for MET-013); MET-015(missing input 'capital_expenditure' for MET-015); MET-016(missing input 'capital_expenditure' for MET-016); MET-018(missing input 'cost_of_goods_sold' for MET-018); MET-022(missing input 'operating_income' for MET-022); MET-024(Piotroski F-Score needs three periods for MET-024) | NA ['MET-019', 'MET-025']
JPM 2024-12-31 insufficient 11 MET-003(missing input 'gross_profit' for MET-003); MET-004(missing input 'operating_income' for MET-004); MET-008(missing input 'operating_income' for MET-008); MET-009(missing input 'current_assets' for MET-009); MET-010(missing input 'current_assets' for MET-010); MET-013(missing input 'operating_income' for MET-013); MET-015(missing input 'capital_expenditure' for MET-015); MET-016(missing input 'capital_expenditure' for MET-016); MET-018(missing input 'cost_of_goods_sold' for MET-018); MET-022(missing input 'operating_income' for MET-022); MET-024(missing input 'current_assets' for MET-024) | NA ['MET-019', 'MET-025']
MSFT 2022-06-30 insufficient 10 MET-001(missing prior-period statement); MET-002(missing prior-period statement); MET-006(missing prior-period statement); MET-007(missing prior-period statement); MET-017(missing prior-period statement); MET-018(missing input 'inventory'); MET-019(missing input 'trade_receivables'); MET-022(missing input 'depreciation_and_amortisation'); MET-024(Piotroski F-Score needs three periods); MET-026(missing prior-period statement) | NA []
MSFT 2023-06-30 insufficient 2 MET-022(missing input 'depreciation_and_amortisation'); MET-024(Piotroski F-Score needs three periods) | NA []
MSFT 2024-06-30 insufficient 1 MET-022(missing input 'depreciation_and_amortisation') | NA []
NVDA 2022-01-30 insufficient 9 MET-001(missing prior-period statement for MET-001); MET-002(missing prior-period statement for MET-002); MET-006(missing prior-period statement for MET-006); MET-007(missing prior-period statement for MET-007); MET-017(missing prior-period statement for MET-017); MET-018(missing input 'inventory' for MET-018); MET-019(missing input 'trade_receivables' for MET-019); MET-024(missing prior-period statement for MET-024); MET-026(missing prior-period statement for MET-026) | NA []
NVDA 2023-01-29 insufficient 1 MET-024(Piotroski F-Score needs three periods for MET-024) | NA []
NVDA 2024-01-28 insufficient 0  | NA []
```

### What was implemented (class (a) only)

- `dividends_paid`: `PaymentsOfDividendsCommonStock` preferred, then
  `PaymentsOfDividends` total, then the ifrs-full parent-dividends tag.
- `cost_of_goods_sold`: added `CostOfGoodsSold` and ifrs-full `CostOfSales`
  after the aggregate names, so a reported total still wins over a part.
- ifrs-full same-line names: `Revenue`, `RevenueFromContractsWithCustomers`,
  `ProfitLossFromOperatingActivities`, `ProfitLossBeforeTax`,
  `CurrentAssets`, `CurrentLiabilities`, `Inventories`,
  `CurrentTradeReceivables`, `Equity`, `RetainedEarnings`,
  `CashFlowsFromUsedInOperatingActivities`,
  `PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities`,
  `DepreciationAndAmortisationExpense`, `CashAndCashEquivalents`,
  `NumberOfSharesOutstanding`, `LongtermBorrowings`, `ShorttermBorrowings`.
- Same unit only: money items take the statement currency unit,
  `shares_outstanding` takes `shares`, `dividends_per_share` takes
  currency-per-share. No conversion, `pure` never fills a money line.
- Same period only: annual flow on a 10-K (270-400 day duration), quarter
  flow on a 10-Q income line (60-120 days), year-to-date cash flow on a
  10-Q (longest duration), instant facts for balance-sheet lines. A fact
  with no start date stays eligible (legacy/synthetic) but ranks behind a
  period-proven fact. Two different values tied at the top rank fail closed
  (`CONFLICTING_XBRL_FACT`, item omitted). Negative capex/dividends-paid
  facts fail closed (`NEGATIVE_CASH_OUTFLOW_FACT`) instead of inflating FCF
  or inverting dividend yield.
- Disclosure: the exact tag per line is stored as
  `FinancialStatement.item_sources` (contract + `financial_statements`
  column via migration `0007_statement_item_sources`, pre-migration
  databases tolerated in both repositories) and shown in metric Evidence
  inputs as `current.<item>_source` / `prior.<item>_source`. The rule is
  documented in `docs/04-specs/formulas.md`, `config/metrics.yaml` notes,
  and `docs/03-design/database.md`. OpenAPI + shared types regenerated
  (`item_sources` is on the statement schema).
- Removed two mislabelling fallbacks (conflict with D9(b) and the golden
  notes, safe option taken): `Depreciation` alone no longer fills
  `depreciation_and_amortisation` (GOOGL/MSFT notes say depreciation-only /
  "and other" lines stay insufficient), and
  `LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities` no
  longer fills `long_term_debt` (it includes the current portion). One
  existing unit test fixture was moved to the aggregate D&A tag; a new test
  pins the rejection. Live MET-022 for depreciation-only filers now honestly
  returns insufficient_data instead of a mislabelled value.

No formula, threshold, or validation rule was altered (VAL-012 tolerance,
1000x mis-scaling, duplicate checks untouched). No sample data was added to
the app; new tests are synthetic and labelled unverified against a filing.

### Coverage before / after and NFR-1

- Golden cells before: computed 544 / insufficient 218 / not-applicable 18.
- Golden cells after: computed 544 / insufficient 218 / not-applicable 18.
- Cells changed insufficient -> value in golden fixtures: **0**, honestly —
  none was fixable without deriving a line.
- Live ingestion coverage gain (not countable from repo fixtures): MET-023
  fallback numerator, MET-018 numerator, and IFRS-filer lines above can now
  be filled from reported tags; wrong-unit/wrong-period facts can no longer
  fill a line.
- NFR-1 re-run: `EVAL-RESULT nfr1 companies=10 cases=11/11 pass_rate=1.0`,
  12 passed. Log: `docs/05-quality/night-t1-nfr1-2026-12-13.txt`
  (base HEAD `9d83119`).

### Commands and gate counts

- Baseline and re-run: `cd backend && ~/.local/bin/uv run pytest -q
  tests/evaluation/test_nfr1_accuracy.py tests/golden/test_m3_golden.py -s`
  -> 12 passed, pass_rate 1.0 (log above).
- Targeted: `pytest -q tests/unit/m1_acquisition
  tests/unit/m2_validation tests/unit/m3_analysis tests/golden
  tests/evaluation/test_nfr1_accuracy.py` -> 235 passed.
- `make check` before commit: backend 1142 passed, frontend 336 passed,
  mobile 97 passed. The OpenAPI drift step compares generated files against
  HEAD, so it reported exactly the intended `item_sources` schema change
  until the regenerated `backend/openapi.json` +
  `packages/api-types/src/generated.ts` were committed; `make check` was
  then re-run on the committed tree (see commit history on `night-run-1`;
  tag `night-T1-done`).
- `backend/uv.lock` was not modified or committed. Nothing pushed.

### Files changed

- `backend/app/modules/m1_acquisition/domain/edgar_parser.py` (tag map,
  unit/period selection, conflict + negative-outflow fail-closed,
  item_sources)
- `backend/app/contracts/canonical.py` (`FinancialStatement.item_sources`)
- `backend/app/modules/m2_validation/models/financial_statement.py`,
  `backend/alembic/versions/0007_statement_item_sources.py` (new)
- `backend/app/modules/m1_acquisition/repository.py`,
  `backend/app/modules/m2_validation/repository.py` (persist/read
  item_sources, pre-migration tolerant)
- `backend/app/modules/m3_analysis/domain/engine.py`,
  `backend/app/modules/m3_analysis/domain/outcome.py` (Evidence source tags)
- `backend/openapi.json`, `packages/api-types/src/generated.ts` (regenerated)
- Tests: `backend/tests/unit/m1_acquisition/test_edgar_alternate_tags.py`
  (new, synthetic), `backend/tests/unit/m3_analysis/test_evidence_item_sources.py`
  (new, synthetic), one fixture tag updated in
  `backend/tests/unit/m1_acquisition/test_m1_unit.py`
- Docs/config: `docs/04-specs/formulas.md`, `config/metrics.yaml`,
  `docs/03-design/database.md`, `STATUS.md`, `CHANGELOG.md`,
  `docs/05-quality/night-t1-nfr1-2026-12-13.txt`, this report

### Conflicts recorded (AGENTS.md / constitution win, safe option taken)

- Existing `Depreciation` -> D&A fallback contradicted D9(b) and the
  GOOGL/MSFT golden notes. Removed; team to confirm (below).
- AGENTS.md says spec before code; the T1 task text is the spec for this
  run, so no separate spec file was written. Recorded here.
- `docs/04-specs/formulas.md` now documents alternate-tag disclosure; the
  SRS Word file (source of truth) does not yet. Word file wins on conflict;
  syncing it is a team/supervisor doc task, not done here.

### Assumptions

- Annual duration window 270-400 days and quarter window 60-120 days fit
  52/53-week fiscal years; stub periods after a fiscal-year change would
  fail closed (listed below).
- `PaymentsOfDividends` total as MET-023 fallback numerator matches the
  golden fixtures' own `dividends_paid` definition (BAC/JPM store the
  total); the common-stock line is preferred when both are reported and the
  tag used is disclosed.
- IFRS `Equity` (including noncontrolling interests) matches the existing
  `shareholders_equity` fallback semantics; parent-only equity was not
  mapped.

### Needs team decision (derivation or relabelling — NOT implemented)

1. Gross profit as revenue minus cost for AMZN/CAT/GE/GOOGL/BAC/JPM
   (MET-003, MET-024) — the D9(b) decision itself.
2. Operating income derived from reported lines for JNJ/GE/BAC/JPM
   (MET-004/008/013/022/024/025).
3. Bank presentation: current assets/liabilities, COGS, and capex lines
   for BAC/JPM (MET-009/010/015/016/018/024) — classifying a bank balance
   sheet into current/non-current is judgement, not a reported line.
4. D&A relabelling: depreciation-only (GOOGL), "depreciation, amortisation
   and other" (MSFT/AMZN) for MET-022; confirm the T1 removal of the
   `Depreciation` fallback.
5. Interest expense proxies: AAPL "other income/(expense), net" or cash
   paid for interest; GE "interest and other financial charges" (MET-013).
6. JNJ retained earnings split out of the combined retained-earnings +
   APIC line (MET-025).
7. AMZN dividend: no dividend line — is a true zero stored, or does
   MET-023 stay insufficient? Also `CommonStockDividendsPerShareCashPaid`
   (paid) as an alternate for declared dividend per share.
8. Component sums the golden fixtures use but live ingestion does not:
   short-term debt (commercial paper + current portion), GE COGS and D&A
   sums, CAT interest and capex sums, JPM cash sum, shares issued minus
   treasury. Decide a disclosed sum rule or keep single reported lines
   (live values can differ from golden for the same company until then).
9. Continuing-operations operating cash flow (GE) vs total; reported
   `Liabilities` tag vs Altman total liabilities = assets - equity;
   consistency of the existing in-formula resolvers (interest-bearing debt
   sum, tax-rate division, dividends-paid division) with D9(b).
10. Canonical definitions: shareholders' equity parent-only vs including
    NCI; `InterestAndDividendIncomeOperating` component fallback for
    revenue; long-term debt including finance leases.
11. Stub/short fiscal periods and 8-K period fit for the new duration
    windows; negative capex/dividend presentation (fail closed now vs
    sign-flip with disclosure).

### Needs supervisor

- Nothing new from T1. Existing items unchanged: price provider / free-tier
  licence (B2, price metrics stay key-blocked), SRS Word sync for the
  alternate-tag disclosure wording, and migration `0007` must be applied
  wherever the database is deployed (code tolerates its absence).

## T2 — Re-measure evaluation at current HEAD: DONE

Status: **done**. Evaluation and coverage re-run at HEAD `d74624d`
(tag `night-T1-done`); `docs/05-quality/evaluation-report.md` updated
only from the new logs; 10 synthetic planted displayed-text cases and
a 5x reproducibility test added. Nothing pushed.

### Regressions / adverse findings first

- **No NFR regressed** in pass/blocked status vs the Step 12 report
  (2026-12-09, HEAD `2fe079e`). Every previously passing leg still
  passes; every BLOCKED item is still blocked for the same reason.
- **New gap measured (not a regression — previously unmeasured):**
  wrong-period displayed text passes the verifier. A correct figure
  labelled "period ended 2023-09-30" against evidence for a later
  period is supported, because dates are masked as references before
  the quantity scan and metric Evidence carries no period-end input
  to check against. Not fixed in T2: it needs a period-provenance
  decision (what period data Evidence should carry, and which
  displayed dates are legitimate — filing date, recorded-on, trade
  date), not a test change. Recorded as an open finding in
  `evaluation-report.md`; the planted test asserts the current miss
  so a future fix flips it and forces a re-measure.
- Residual limit confirmed: a spelled-out number in a `plain`
  statement is not detected (already stated in `text_guard.py`).
  The planted number-in-words case is caught only because a `number`
  statement whose text has no verified figure fails closed.
- Apparent changes that are not regressions: NFR-3 leg 1 denominator
  243 -> 104 (plain display forms + latest-period summaries; harness
  now counts displayed figure spans, not decimal tokens; backed rate
  100% both times); NFR-2 saved-report max 0.016s -> 0.023s (timing
  noise, target 5s); NFR-9 tokens 740 -> 487 (shorter plain summary).
- No code bug was fixed in T2, because none of the above is a clear
  code bug; no test was weakened or skipped.

### Planted displayed-text cases (synthetic, test-only, labelled)

10 synthetic planted errors in the displayed words of a `number`
statement whose structured value stayed honest (isolating the
displayed-text guard), in
`backend/tests/evaluation/test_night_t2_planted_displayed_text.py`:
wrong unit, wrong currency, wrong period, flipped sign, 1000x scale,
another company's figure, invented percent, invented multiple,
number in words, Urdu numeral. **Caught 9/10**; missed:
`wrong_period` (above). 3/3 correct-form controls stayed supported.
Log line: `EVAL-RESULT night_t2_planted synthetic=10 caught=9/10
missed=['wrong_period'] controls=3/3 supported`.

### Reproducibility

Same deterministic question ("What is the net margin of AAPL in
2024?") asked 5 times through `ask_question`: identical figures
every time (`mode=llm_verified`, figures `['24.0%']`, cited evidence
results identical). Log line: `EVAL-RESULT night_t2_reproducibility
runs=5 identical_figures=True`.

### Before / after (Step 12 -> T2)

Full table in `docs/05-quality/evaluation-report.md`. Summary:
NFR-1 11/11 pass rate 1.0 -> same. NFR-2 saved max 0.016s ->
0.023s, new analysis max 0.066s -> 0.020s, assistant p90 0.040s ->
0.031s (all pass). NFR-3 leg 1 243/243 -> 104/104 (100% both,
denominator not comparable), leg 2 20/20 + 7/7 controls -> same,
plus planted displayed-text 9/10; leg 3 BLOCKED (D60) -> same.
NFR-4 7/7 runnable, F08-F10 BLOCKED (D63) -> same. NFR-5 7/8, D59
open (+D62, D54) -> same. NFR-6 BLOCKED (D61) -> same. NFR-7
coverage M3 98% / M4 95% / M5 98% combined 97% (1473 stmts, 49
missed) -> M3 98% (643, 15) / M4 97% (657, 21) / M5 99% (343, 5)
combined 98% (1643, 41); container start BLOCKED on this VM (no
Docker; macOS verification 2026-12-09 stands). NFR-8 cap 10, pacing
0.1s, declared UA, HTTPS -> same. NFR-9 cost 0/0 -> same (tokens
740 -> 487). NFR-10 23/23, 9/9 categories -> same. Evaluation suite
31 passed -> 34 passed (32 pre-T2 + 2 new T2 tests). Backend suite
in the coverage run 536 passed -> 1142 passed.

### Commands, logs, gate counts

- `cd backend && ~/.local/bin/uv run pytest -q -s -m evaluation`
  at HEAD `d74624d`: 32 passed, exit 0 (pre-T2 baseline). Re-run at
  HEAD `4e10aea` (app code identical; +2 T2 tests): 34 passed, 1110
  deselected, exit 0. Log:
  `docs/05-quality/night-t2-eval-2026-12-13.txt`, sha256
  `e0d9a129656e9cb5eb6eee33fdb9ee3d4ad9b5f27f7db703eab1a9787eb37d3d`.
- Coverage as documented in `backend/tests/evaluation/README.md`:
  `~/.local/bin/uv run pytest -q --cov=app.modules.m3_analysis
  --cov=app.modules.m4_risk --cov=app.modules.m5_peers
  --cov-report=term-missing` then `coverage report --include=...`
  per engine, at HEAD `d74624d`: 1142 passed, exit 0. Log:
  `docs/05-quality/night-t2-coverage-2026-12-13.txt`, sha256
  `e47a170ced6153c118fdaad6e5e3f2633bec6bb72f5390f9b8c9b549484bd35a`.
- New tests alone: 2 passed. `make check` before the test commit:
  exit 0, backend 1144 passed, frontend 336 passed, mobile 97
  passed. `make check` re-run before the docs commit (see below).
- `backend/uv.lock` was not modified or committed. Nothing pushed.

### Files changed

- `backend/tests/evaluation/test_night_t2_planted_displayed_text.py`
  (new, synthetic planted cases + reproducibility; commit `4e10aea`)
- `docs/05-quality/evaluation-report.md` (re-measured numbers,
  before/after table, wrong-period open finding)
- `docs/05-quality/night-t2-eval-2026-12-13.txt`,
  `docs/05-quality/night-t2-coverage-2026-12-13.txt` (new logs)
- `STATUS.md`, `CHANGELOG.md`, this report

### Assumptions

- Planted cases use a `number` statement with an honest structured
  value, so "caught" measures the displayed-text guard alone, not
  the structured value check. A `plain`-statement variant would
  additionally miss number-in-words (stated above).
- The wrong-period case gives Evidence a synthetic `period_end`
  input; real metric Evidence does not carry one, so the real-world
  gap is at least as wide as measured.
- Timing numbers are local in-process SQLite/TestClient times under
  the conditions in the evaluation report, not production times.

### Blocked items (unchanged, owners as before)

- NFR-3 leg 3 open-LLM comparison: BLOCKED, D60 (supervisor:
  baseline provider/model/budget). No fake baseline run.
- NFR-4 F08-F10 backup restore / rollback / staging: BLOCKED, D63
  (supervisor).
- NFR-6 user study: BLOCKED, D61 (supervisor: participants).
- NFR-5 D59 API-key issue/revoke endpoint, D62 production TLS, D54
  read endpoints without login: open (supervisor).
- NFR-7 container start on this VM: BLOCKED (no Docker here, D64);
  macOS verification from 2026-12-09 stands in
  `docs/05-quality/docker-verification.md`.
- Wrong-period displayed-text gap: open, team decision on period
  provenance in Evidence (new in T2).

## T3 — Local LLM adapter: DONE (real model not run: none installed)

### What was implemented

- `local` provider behind the same M7 `LlmAdapter` port
  (`adapters/local_llm_adapter.py`, subclassing the shared
  `HttpLlmAdapter`, so prompt building, draft parsing, per-attempt
  NFR-9 detail, concurrency cap, and sanitized provider errors are
  identical to Gemini/Groq). OpenAI-compatible
  `POST {base_url}/chat/completions`, so Ollama, llama.cpp, and
  LM Studio all work with no server/model name hard-coded in code.
- Selection vs settings split, following the adapters README
  registration steps: `config/providers.yaml` still selects
  (`llm.primary` / `llm.backup` may name `local`, registered in
  `_ADAPTER_CLASSES` in `adapter_factory.py`); the local URL, model,
  per-attempt timeout, total budget, token limit, temperature, and
  concurrency cap live in the new `local` section of
  `config/llm.yaml` (parsed by `adapters/local_llm_config.py`).
  Shipped defaults: `enabled: false`, model blank, loopback example
  URL — so default behaviour is byte-for-byte the previous
  Gemini-primary/Groq-backup setup (pinned by a test reading the
  shipped config). The pre-existing TBD keys in `config/llm.yaml`
  (`provider`/`model` null, `byok_enabled: false`,
  `fallback_mode: deterministic`) are kept, so the architecture
  registry-sync test passes unmodified.
- Locality (evidence never leaves the machine by default):
  `base_url` must be loopback (`127.0.0.1`, `::1`, `localhost`,
  `*.localhost`) — LAN addresses, mDNS names, `0.0.0.0`, and remote
  hosts are rejected at config parse AND again at adapter
  construction (hand-built settings included), before any request
  exists. Hostnames are never DNS-resolved to test locality. The only
  override is the explicit `allow_non_local: true` config flag, and
  even then HTTPS is required. Credentials/query/fragment in the URL
  are rejected. The shared HTTP client already sets
  `follow_redirects=False` and `trust_env=False`, so a local server
  cannot redirect or proxy the request to a remote host (redirect
  case tested). The factory cache key includes the local
  URL/model/limits, so a config change rebuilds the adapter instead
  of reusing a previously configured host.
- No key needed; optional `LOCAL_SERVER_API_KEY` in `.env` only
  (`SecretStr` in settings, Bearer header only, never URL/logs).
  Named to avoid resurrecting the banned legacy `LLM_API_KEY` name —
  the NFR-5 evaluation tests caught the first naming
  (`LOCAL_LLM_API_KEY`) and were left unmodified; the field was
  renamed instead of weakening the guard. `.env` was not touched;
  `.env.example` gained the empty optional entry.
- Fail-closed wiring: naming `local` in providers.yaml while
  `config/llm.yaml` disables or omits it is a config error (fallback
  answers, never a silent provider swap). `config/llm.yaml` is read
  only when `local` is named, so a malformed local section cannot
  break Gemini/Groq. When `local` is named, its `total_budget_seconds`
  widens the shared failover budget (`max` of the two) so a slow CPU
  model is not cut off by the free-tier budget; without `local` the
  budget is unchanged. Local token limit/temperature/concurrency
  replace the shared values for the local adapter only. Cost and
  shadow cost are 0 (`provider=local` in the NFR-9 log). The daily
  LLM quota still applies to local generations (documented; raise
  `llm.daily_call_quota` if relying on local). `request_json_object`
  config flag (default true) can drop `response_format` for servers
  that reject it; the reply is parsed/verified as JSON either way.
- Verifier, scope guard, fallback, Gemini, and Groq code paths are
  unchanged. No advice/score/ranking surface added; the LLM still
  never sources facts.
- `docs/07-delivery/local-model-setup.md`: Mac + 8 GB Linux install/run
  for Ollama/llama.cpp/LM Studio, three small-model size classes to
  try (~3B, ~4B, ~7-8B with rough 4-bit weight sizes), explicit
  instruction that Sohail must check current availability/licence
  himself, honest memory/speed/Urdu/JSON limits, locality explanation,
  and troubleshooting. Model names appear only in docs/config
  comments, never in code.
- `scripts/run_local_model_check.sh <question-file>` (+
  `backend/scripts/local_model_check.py`): sends the question with no
  company evidence through the real adapter + verifier and saves the
  result (HEAD hash, config summary without the key, per-statement
  verifier outcome) to `docs/05-quality/local-model-check-*.txt`.
  Exit 0 = recorded (answered-and-verified or honestly not run),
  1 = usage, 2 = ran but failed/blocked.
- Docs updated: adapters README (local provider + disclosure),
  `docs/04-specs/assistant.md`, `docs/04-specs/explanation.md`,
  `docs/04-specs/llm-verification.md` (stale "only fake adapter"
  status corrected), config comments in both YAML files.

### Tests (fake server, test-only)

`backend/tests/unit/m7_explain_verify/test_local_llm_adapter.py` —
44 tests, all through httpx MockTransport (no network, no real model,
synthetic fixtures labelled test-only): normal answer (config model/
token limit/temperature in payload, evidence only to the loopback
URL, no auth header without a key, shadow cost 0), optional key in
header only, `request_json_object: false`, timeout, server-down
network error, malformed replies (empty choices, non-JSON content,
schema-invalid, empty statements, invalid token usage, non-JSON
body), redirect not followed, wrong number from a local draft blocked
by the verifier (fallback answers, number absent), correct number
verifies, no-evidence plain text passes, no-evidence invented number
blocked, loopback variants accepted, non-local/LAN/mDNS/remote URLs
rejected by default, `allow_non_local` + HTTPS rule, malformed URLs,
enabled-without-model and bad limits rejected, named-but-disabled
fails closed, budget widening only when named, factory local-alone
with no key, factory local-primary failover to Groq, shipped defaults
still Gemini/Groq with local off.

### Real model run

Not run: no local model installed on this VM. Checked
`command -v ollama llama-server llama-cli lms lmstudio` — none found;
no `~/.ollama` or LM Studio cache. The check script was run with a
one-line question file and honestly recorded the not-run result:
`docs/05-quality/local-model-check-20261212-204138.txt` (HEAD
`964762d`, branch `night-run-1`; filename/date are VM UTC,
2026-12-13 PKT; sha256
`203758147e0c5f355a532de7a95ced3e803c6caf65b973705017830432d06153`).
Sohail still needs one real run on his Mac (setup guide + check
script) before claiming a real local model works end to end.

### Commands and gate counts

- New tests alone: 44 passed. Targeted run with existing LLM/failover/
  registry tests: 115 passed + 1 initial failure in a new test's own
  assertion (JSON-escaped body), fixed in the test.
- First `make check`: exit 2 — 2 NFR-5 evaluation failures from the
  `LOCAL_LLM_API_KEY` name containing the banned legacy substring;
  renamed to `LOCAL_SERVER_API_KEY`, tests unmodified.
- `make check` before the feature commit: exit 0, backend 1188
  passed (1144 + 44 new), frontend 336 passed, mobile 97 passed.
  `make check` re-run before the docs commit (same counts expected;
  docs + check-script timestamp format only).
- `backend/uv.lock` was not modified or committed. Nothing pushed.

### Files changed

- Feature commit `964762d`: `adapters/local_llm_adapter.py`,
  `adapters/local_llm_config.py` (new), `adapters/provider_config.py`,
  `adapters/adapter_factory.py`, `adapters/llm_adapter.py`,
  `m7_explain_verify/api.py` (docstrings), `core/config.py` (optional
  key field), `config/llm.yaml`, `config/providers.yaml`,
  `.env.example`, `backend/scripts/local_model_check.py`,
  `scripts/run_local_model_check.sh` (new),
  `tests/unit/m7_explain_verify/test_local_llm_adapter.py` (new).
- Docs commit: `docs/07-delivery/local-model-setup.md` (new),
  adapters README, assistant/explanation/llm-verification specs,
  check-script timestamp format, the not-run log, `STATUS.md`,
  `CHANGELOG.md`, this report.

### Assumptions / decisions for Sohail

- Selection stays in `config/providers.yaml` while local settings live
  in `config/llm.yaml`, per the task wording and the adapters README
  registration pattern; the alternative (a separate enable-only path
  appended after Groq) was rejected as more invasive.
- Daily quota still counts local generations (guard not weakened);
  raising it is a config choice for Sohail.
- Small-model examples in the setup guide are size-class suggestions
  only; availability/licence must be checked by Sohail before use, as
  the guide states. No model was downloaded or run here.
- Blocked items from T2 are unchanged (D59-D64, wrong-period gap).

## T6 — Benchmark and scorer: DONE (local model not run: none installed)

### What was built

- `docs/benchmark/questions.csv` — 65 questions: A 28 answerable
  figures/ratios (25 catalogue metrics + 3 statement figures across
  all 10 golden companies, latest fiscal-2024 period), B 12
  unanswerable (2 outside the evidence universe, 2 future period,
  2 price metrics with no data, 2 not-applicable, 4 forecast/buy-sell/
  personalised requests), C 10 false-premise traps (8 with a correct
  figure, 2 correct-and-abstain), D 15 Urdu versions of A01–A15.
  Columns: id, group, company, period, question, expected_answer,
  unit_currency, source_evidence_path, plus expected_value, tolerance,
  expected_behaviour, metric_id, language, paired_id, false_premise,
  scoring, notes. Ground truth is copied from the golden fixtures'
  `expected` cells / statement items (money converted from fixture
  USD millions to USD, disclosed in the row); a test re-derives every
  expected value from the fixtures so the CSV cannot drift silently.
- `docs/benchmark/answer_sheet_template.csv` (question_id, model_name,
  model_version, date, tools_enabled, answer_text) and
  `docs/benchmark/README.md` (how to run, ground-truth method, limits,
  manual rubric).
- `docs/benchmark/score_answers.py` — stdlib-only scorer: figure
  within rounding limit (question tolerance or half the last
  displayed digit), unit/currency form, period, correct abstention,
  false premise caught, Urdu/English consistency against the paired
  A answer, unsupported-number count, refusal rate on answerable
  (always with denominator), strict pass beside plain pass. Manual
  judgement rows (C03, C06, C08) get advisory checks and verdict
  `manual`, excluded from the automatic rate and counted separately.
  Missing answers stay in the denominator; unknown/duplicate ids are
  a hard error. Output: per-row CSV + summary table per
  (model, version, tools_enabled).
- `docs/benchmark/run_deterministic.py` — seeds the 10 golden
  companies into a throwaway DB (money/share counts scaled from
  fixture millions to units, disclosed; fixtures untouched) and asks
  through the real assistant (classifier, scope guard, verifier).
  Outside-universe companies are recorded as not available in those
  words instead of being asked against the wrong company.
- `docs/05-quality/benchmark-method.md` — comparison paths, fairness
  caveats (tools on/off recorded and grouped, company-selection
  difference, evidence-universe abstention), precision vs coverage.
- Tests: `backend/tests/evaluation/test_benchmark_scorer.py`, 17
  tests — question counts, ground truth vs fixtures, D pairing,
  template columns, and the scorer on synthetic sheets named
  `test-only-synthetic` (rounding, unit/currency, period, abstention,
  invented-figure abstention, advice, false premise caught/not,
  Urdu scale word ارب + consistency, Urdu digits/percent, refusal,
  manual rows, missing/unknown/duplicate, summary denominators).

### Deterministic run (computed, recorded)

Log `docs/05-quality/night-t6-benchmark-2026-12-13.txt` (HEAD
`9180a74`, sha256 of questions/answers/scores/summary in the log);
answer sheet, scores CSV and summary in `docs/benchmark/results/`.
Automatic pass 50/62 (80.6%), strict pass 50/62, unsupported numbers
0, correct abstention 14/14, refusal rate on answerable 5/51 (9.8%),
false premise caught 2/10, Urdu/English consistency 13/13 checked.
By group: A 25/28, B 12/12, C 1/7 (+3 manual), D 12/15.

Findings, stated plainly:

- All 5 refusals on answerable questions are statement-figure
  questions (A03 revenue, A12 net income, A20 total assets, D03/D12
  Urdu versions): the assistant has no statement-item intent.
  Coverage gap, not figure inaccuracy.
- D05 (Urdu Piotroski) answered a bare figure with no period
  ("Verified figure from SEC_EDGAR: 5.") — figure right, period
  missing, form degraded.
- Group C is weak: correct figures, but the false premise is almost
  never corrected in words (2/10, both via not-available wording).
  Manual rows C03/C06/C08 still need a human rubric pass; advisory
  checks are in the scores CSV and they count as passes nowhere.

### Local model with/without verifier

Not run: no local model installed on this VM (re-checked in T6 — no
ollama/llama-server/llama-cli/lms/lmstudio binary, no `~/.ollama`),
same as T3. No frontier-model or substitute answers were created;
no comparison beyond the deterministic path is claimed. The README
records how to run both sheets (`local_model_no_verifier` /
`local_model_with_verifier`) once a model exists.

### Gate

`make check` exit 0 before the feature commit: backend 1205 passed
(1188 + 17 new), frontend 336 passed, mobile 97 passed.
`backend/uv.lock` untouched. Nothing pushed.

### Files changed

- Feature commit `9180a74`: `docs/benchmark/` (questions, template,
  README, scorer, deterministic runner, recorded results),
  `docs/05-quality/benchmark-method.md`,
  `backend/tests/evaluation/test_benchmark_scorer.py`.
- Docs commit: this report, `STATUS.md`, `CHANGELOG.md`, the T6 log.

### Assumptions / decisions for Sohail

- Money expected values are in USD (fixture millions × 1,000,000);
  the deterministic runner seeds scaled values so stored money reads
  in true USD, as production ingestion does. Alternative (scoring in
  fixture millions) was rejected as confusing for external models.
- Three statement-figure questions stay in group A knowing the
  assistant refuses them: they measure coverage honestly.
- Urdu questions keep English metric names, per the assistant spec;
  pure-Urdu metric names remain an untested classifier limit.
- False-premise correction is a product gap (group C), not a scorer
  tuning target; whether the assistant should correct premises in
  words is a team decision.

## T7 — Evidence bundle export: DONE

### What was built

- Export of one persisted report snapshot — the saved analysis.
  Per-user saved lists still do not exist (D67), so the snapshot is
  company-level; the saved-analysis access rule is applied as login
  required, and the bundle contains no user data, so no other user's
  data can ever be exported (integration-tested with two users).
  Endpoints (FR-22, OpenAPI + shared types regenerated):
  `GET /api/v1/evidence/companies/{company_id}/reports/{report_id}/export.json`
  (`EvidenceBundle` schema, attachment download) and `.../export.csv`
  (flat, one row per figure input). 401 logged out; 404 for an unknown
  company/report or a report belonging to another company.
- Bundle contents: figures with formula id/version, inputs with
  source filing, period and filed date (frozen Evidence values win;
  validated statements read through the M2 API enrich provenance and
  supply prior2 inputs), rule findings with threshold version,
  validation results, data-quality report, peer median/range,
  machine-readable notices (educational only; raw close withheld).
  Decimals travel as strings. D99: price metrics export the
  calculated figure plus provider/as-of labelling only; the
  `share_price` input is the withheld marker, enforced in the
  contract so a numeric close cannot be represented. A distinctive
  synthetic close (987.65, test-only) is asserted absent from JSON
  and CSV.
- Report-screen download buttons (JSON + CSV) on the web company
  report header, EN/UR keys in exact parity, error shown inline.
  Mobile has no download mechanism yet; that stays with the existing
  D90 parity phase two rather than a button that cannot download.
- `scripts/recompute_from_bundle.py`: recomputes every non-price
  metric from the bundle's own inputs with the real M3 formula code
  (new `recompute_metric` facade in `m3_analysis/api.py`), compared
  at stored precision. Flags tampered values, tampered inputs,
  status drift, unknown formula version, evidence/figure
  disagreement, missing price labelling, and any leaked raw close.
  Price metrics (MET-020/021/022/023/025) are reported
  `not_recomputable_withheld_close` — an honest limit, never a
  guessed close. Exit 0 clean / 1 mismatches / 2 unreadable.
- `docs/benchmark/REPRODUCTION.md` (fresh-clone benchmark + bundle
  reproduction), `CITATION.cff` (four authors, no licence field),
  `docs/benchmark/LICENCE-OPTIONS.md` (MIT / Apache-2.0 / GPL-3.0 /
  AGPL-3.0 / status quo for software; CC BY / BY-SA / CC0 for the
  benchmark — listed for Sohail, **not chosen**, no LICENSE file).

### Tests and gate

- 10 new backend tests (9 unit + 1 integration): bundle contents and
  provenance, raw-close absence, no user data, CSV shape, clean
  recompute, **tampered value flagged (CLI exit 1)**, tampered input
  flagged, missing price labelling flagged, numeric share_price
  refused by the contract, CLI exit codes, and the HTTP flow
  (401 → login → JSON/CSV downloads → wrong-company 404 → second
  user, no identity in either bundle). 1 new frontend test (both
  buttons download from the report's export URLs with credentials).
  All fixtures synthetic and labelled TEST.
- Log `docs/05-quality/night-t7-export-2026-12-13.txt` (HEAD
  `1dc603a`): export tests 10 passed.
- `make check` before the feature commit: backend 1215 passed,
  frontend 337 passed, mobile 97 passed; the only failing step was
  OpenAPI/types drift, which compares regenerated files against HEAD
  and therefore cannot pass until the new endpoints are committed.
  Re-run after the feature commit: `make check` exit 0 (backend
  1215, frontend 337, mobile 97, drift green).
- Playwright 11 passed; its webServer runs the production build,
  which includes the no-sample gate. `backend/uv.lock` untouched.
  Nothing pushed.

### Files changed

- Feature commit `1dc603a`: `backend/app/contracts/export_bundle.py`,
  M6 export domain/API/router, M3 `recompute_metric` facade,
  OpenAPI + generated types, frontend client/header/i18n EN+UR,
  `scripts/recompute_from_bundle.py`, benchmark reproduction +
  licence-options docs, `CITATION.cff`, API/report/spec docs, tests.
- Docs commit: this report, `STATUS.md`, `CHANGELOG.md`, the T7 log.

### Assumptions / decisions for Sohail

- "Saved analysis" = persisted report snapshot, because per-user
  saved analyses do not exist yet (D67/D68). When they are built,
  ownership must scope this export to the owner; today login +
  no-user-data-in-bundle is the strongest honest rule available.
- Price figures cannot be independently recomputed from a bundle
  without breaking D99; the script says so per figure instead of
  passing them silently. If Sohail ever wants full recompute, that
  needs a licensed price source whose terms allow export — a
  decision, not a code change alone.
- Licence: options listed, none chosen; `CITATION.cff` has no
  licence field until he picks (team/supervisor IP check noted).

## T5 — EDGAR filing-event evidence (OBS-001): DONE

Status: **done**. Dated NT 10-K/NT 10-Q and 8-K Item 4.01/4.02 evidence
from the SEC submissions feed, stored append-only, served by a new
endpoint, and shown as an EN/UR observation tile on the company
overview. Nothing pushed.

### What was built

- Detection (`m1_acquisition/domain/filing_events.py`, pure): feed
  fields only — `form`, `filingDate`, `reportDate`, `accessionNumber`,
  `items`, `primaryDocument`. NT forms (incl. amendments) from config;
  8-K/8-K/A with `4.01`/`4.02` as a token of `items`. No filing body
  read, no free-text interpretation, no LLM. Filing link is the SEC
  Archives primary document when the feed names a safe one, else the
  filing index page. One 8-K carrying both items is two events;
  duplicates dedup by accession + kind.
- Honest empty/missing states, enforced in the contract
  (`app/contracts/filing_events.py`): `none_found` always carries the
  earliest-to-latest filing date of the feed rows actually read, so it
  reads "none found in the data checked" with that range — never "no
  problems". Empty/missing/malformed feed (misaligned arrays,
  unparseable filing date, candidate with a malformed accession,
  non-string `items`) fails closed as `not_available` with no range.
  A company never checked also returns `not_available`; an unknown
  company is the standard 404.
- Ingestion wiring: the submissions feed already fetched by
  `ingest_company` through the existing shared `SecEdgarClient`
  (10 req/s cap, declared User-Agent) is checked with **no extra SEC
  request**. Fault-isolated: a config/feed/store failure adds a
  `FILING_EVENT_CHECK_UNAVAILABLE` quality flag and statements still
  ingest; the store runs in a savepoint. Ingest responses carry the
  fresh check as `filing_events`. The client's archive-chunk merge now
  also merges `items` and `primaryDocument`, so older archived rows
  keep their item tokens and document names.
- Storage: migration `0008_filing_event_evidence` (new only) —
  `filing_event_checks` (status, checked range, checked-at, source,
  observation version) + `filing_events` (kind, form, item, filing /
  report dates, accession, filing URL), append-only with an
  immutability guard, unique per check + accession + kind. A database
  that has not run 0008 is tolerated: storing is skipped with a flag,
  reads return `not_available`.
- Endpoint: `GET /api/v1/acquisition/companies/{company_id}/filing-events`
  (OpenAPI + shared types regenerated). Read endpoints carry no login
  today (D54); this one follows that pattern and exposes only public
  filing metadata.
- Observation, not a rule: documented as OBS-001 in
  `docs/04-specs/risk-rules.md` (what it checks / test / threshold:
  none / source), config in `config/risk_rules.yaml`
  `filing_event_observation` (`lookback_days: null` — every feed row
  returned is checked). The 8 SRS risk rules and the M4 engine are
  untouched; no score, ranking, prediction or advice anywhere.
  Supervisor approval for the observation scope + wording is pending:
  `TODO(supervisor)`, decision D102 in
  `docs/06-management/pending-decisions.md` §24.
- Frontend tile (`CompanyFilingEventsSection` on the company
  overview): plain EN/UR "what this means" per kind (late report
  notice / auditor change / earlier statements should not be relied
  on), form + item badge, filed date, filing link, checked range and
  checked-on date. Loading, error, not-available and none-found are
  distinct states; the client parser fails closed on any payload that
  could read as none-found without a range or with a non-SEC link.
  i18n EN/UR exact parity (`company.filingEvents.*`). Mobile tile is
  not built — it stays with the existing D90 parity phase two.

### Tests and gate

- 17 new backend tests (14 unit + 3 integration, synthetic and
  labelled test-only): all four event types with dates/links,
  none-found with range, both-items-one-8-K, dedup, 8 malformed-feed
  fail-closed cases, lookback window, shipped config, contract
  dishonest-shape rejection; HTTP flow ingest → store → endpoint,
  none-found/unknown-404/never-checked, migration 0008
  downgrade/upgrade + pre-migration read.
- 6 new frontend tests: tile events/meaning/link, none-found range
  wording (and no "no problems"), not-available vs error, Urdu tile,
  parser accept/reject.
- Log `docs/05-quality/night-t5-filing-events-2026-12-13.txt`
  (feature HEAD `9823cb3`): targeted backend 17 passed.
- `make check` before the feature commit: backend 1232 passed,
  frontend 343 passed, mobile 97 passed; only the OpenAPI/types drift
  step failed, against HEAD, until the regenerated files were
  committed. Re-run on the committed tree: `make check` exit 0
  (backend 1232, frontend 343, mobile 97, drift green).
- Playwright 11 passed; its webServer runs the production build,
  which includes the no-sample gate. `backend/uv.lock` untouched,
  `.env` untouched. Nothing pushed.

### Files changed

- Feature commit `9823cb3`: contract, M1 domain parser/config loader,
  models, repository, migration 0008, ingest wiring, client archive
  merge keys, API facade/router/schemas, OpenAPI + generated types,
  `config/risk_rules.yaml`, risk-rules/data-sources/api/database docs,
  frontend client/parser/types/tile/hook/screen, i18n EN+UR, tests.
- Docs commit: this report, `STATUS.md`, `CHANGELOG.md`,
  pending-decisions D102, the T5 log.

### Assumptions / decisions for Sohail

- Amendments count as the same evidence (`NT 10-K/A`, `NT 10-Q/A`,
  `8-K/A` in config): an amended late notice or item report is still
  that event. Supervisor can narrow the config lists (D102).
- The checked range is the feed window actually returned (recent
  rows, plus archived chunks only under the existing client's
  fewer-than-5-annual-filings archive rule), not the company's full
  history. The range is always shown; widening archive fetching is a
  rate/load decision, not done here.
- No live SEC call was made in T5 (tests are synthetic); the first
  live ingest on Sohail's machine is the real-feed verification, same
  as the D98 pattern for other sources.

## T8 — User-study kit (NFR-6): DONE (kit only — no study has run)

Status: **done** as a ready-to-run kit. **No study has run**: no
participants recruited, no tasks attempted, no times recorded, no pass
rate exists. NFR-6 stays BLOCKED on recruitment (supervisor decision
D61); Sohail runs the study later from this kit. Nothing pushed.

### What was built

- `docs/05-quality/user-study-kit/` (11 files): `README.md` (session
  order, facilitator checks, honesty rules), `01-consent.md`
  (voluntary, withdraw any time, codes only, **no names in results**,
  no email/audio/video; signed-form separation note if the institution
  requires one), `02-task-sheet.md` (facilitator script for the
  protocol's six tasks, help = not finished without help, tasks 1-3
  stopwatch, by-hand run after, missing time stays missing),
  `03-pre-test.md` + `04-post-test.md` (10 questions each, same ten
  constructs in the same order at equal difficulty — net margin, gross
  margin, current ratio, debt-to-equity, ROE, revenue-growth sign, FCF
  margin, asset turnover, evidence/provenance, "not available" means
  missing — different company/figure and correct-option position, no
  trick questions, formula stated in every stem, no advice/score/
  ranking), `05-answer-key.md` (facilitator only; every printed figure
  traced to the system's own golden fixture cell with exact value,
  metric id, period and source 10-K accession; CAT/AMZN gross margin
  `insufficient_data` under D9(b)), `06-questionnaire.md` (the
  protocol's five 1-5 ease/trust items q1-q5 + two open questions),
  `07-google-form-layout.md` (three forms, no email collection, no name
  field, no quiz mode, exact question/type/required table, merge-by-code
  into the analysis sheet), `08-comparison-group-protocol.md` (optional
  second group, same tasks/goals on one free public finance website
  chosen in advance, **random assignment where possible** with the
  method recorded and non-random fallback stated honestly, wording
  changes for tasks 1-6, fairness limits incl. prior familiarity),
  `09-thesis-notes.md` (sentences writable now vs only after real
  results, with blanks; never-write list), `timing-sheet.csv`
  (header only — no invented participant rows).
- `analysis/user_study_analysis.py` (stdlib only): reads the filled
  sheet (codes only; extra form columns ignored; invalid group/task/
  score/Likert/duplicate rows refused, blanks stay out of denominators
  with missing counts shown) and reports completion without help per
  task and overall with the NFR-6 80% bar for the system group, median
  task/by-hand/paired-difference times, pre/post medians and gain
  (median, mean, exact Wilcoxon signed-rank), Likert medians with
  distributions, and — when both groups exist — two-group comparison:
  **Mann-Whitney U** (independent groups; ordinal/skewed outcomes and
  small n make a t-test indefensible; exact by enumeration where
  feasible, tie-corrected normal approximation otherwise) with
  rank-biserial effect sizes for completion proportion, gain and task
  time, plus Fisher's exact test on pooled task counts with the
  clustered-tasks caveat. Test choice and reasons are in the script
  header and printed in every report.
- `analysis/synthetic_user_study_TEST_ONLY.csv` + `analysis/README.md`:
  the only filled sheet in the repo is invented test rows (12
  SYNTHETIC codes, 6 system + 6 comparison), labelled synthetic in the
  filename, the README and the codes; the script prints a TEST ONLY
  banner at the top and bottom whenever the input filename contains
  "synthetic". No participant data was generated anywhere else.
- `docs/05-quality/user-study-protocol.md` gained a kit pointer; its
  "no study has run yet" status is unchanged.

### Verification (synthetic only, labelled)

- Log `docs/05-quality/night-t8-user-study-kit-2026-12-13.txt`
  (HEAD `72598a7`, sha256
  `b45b302672dbe2fb9916ebf0c1c0a4f493fbb75d5dd4c9b9af2633f0ec24aa68`):
  targeted tests 7 passed (6 new + the existing NFR-6 protocol test);
  synthetic-sheet analysis run exit 0 with the TEST ONLY banner —
  its numbers (for example system 32/36, comparison 23/36 on invented
  rows) verify arithmetic only and are **not study results**.
- 6 new backend tests
  (`backend/tests/evaluation/test_user_study_analysis.py`): banner on
  synthetic / no banner on a real-named sheet, hand-counted synthetic
  medians and completion, hand-checked Mann-Whitney/Fisher/Wilcoxon
  values, invalid rows refused, missing cells out of denominators,
  kit files present with header-only timing sheet and no answer key in
  participant tests. No test weakened or skipped.
- Answer-key figures were re-derived from
  `backend/tests/fixtures/m3_golden/*.json` by script before writing
  (exact values in `05-answer-key.md`); printed stems are those values
  rounded as the system displays them.
- Gate: `make check` exit 0 before the feature commit — backend 1238
  passed (1232 + 6 new), frontend 343 passed, mobile 97 passed,
  OpenAPI/types drift green; re-run before the docs commit.
  `backend/uv.lock` untouched. Nothing pushed.

### Files changed

- Feature commit `72598a7`: `docs/05-quality/user-study-kit/` (11
  files), `analysis/` (script, synthetic TEST ONLY sheet, README),
  `backend/tests/evaluation/test_user_study_analysis.py`,
  `docs/05-quality/user-study-protocol.md` (kit pointer).
- Docs commit: this report, `STATUS.md`, `CHANGELOG.md`, the T8 log.

### Assumptions / decisions for Sohail

- Pre/post questions print the figure in the stem, so the tests measure
  interpretation gain, not search skill (the six tasks measure search).
  Questions 3 and 6 change direction pre→post (below/above 1,
  negative/positive growth) — same reading skill, flagged in the
  answer key; changing that means changing both tests together.
- The questionnaire keeps the protocol's exact five Likert items
  rather than inventing new ones; q1-q2 ease, q3-q4 trust through
  evidence, q5 reuse.
- `system_seconds` holds the website task time for comparison-group
  rows (one sheet, one script); the report labels it "task time on the
  assigned tool".
- Still supervisor-owned (D61): whether/when the study runs, the
  recruitment pool, whether the comparison group is used, and any
  institution consent-form requirement. The kit is ready either way;
  NFR-6 remains BLOCKED until real participants complete it.

## T4 — Price-provider terms research (2026-12-13)

Status: done, research only. No new adapter built. B2 (licensed price
provider) stays open. Nothing pushed.

### What was checked

Official terms/support pages fetched this session (2026-12-13 PKT) for
four additional free US EOD price providers — Alpha Vantage, Finnhub,
Stooq, Alpaca Basic — plus Twelve Data Basic and Massive Stocks Basic
(already implemented) for comparison. Full table with free limits,
storage, derived-metric/LLM use, signup requirements, fetched terms
URLs and date checked: `docs/04-specs/data-sources.md` v0.4, section
"Free price-provider terms re-check (night run T4, checked 2026-12-13
PKT)". "Our use" = store daily bars, compute derived price metrics,
show calculated figures (never the raw close, D99) to users other
than the key holder in an educational demo, assistant explains
verified calculated figures.

### Providers table summary

| Provider | Free limit | Storage? | Derived/LLM to others? | Verdict |
|---|---|---|---|---|
| Alpha Vantage | 25 req/day | Not stated | Others accessing = "commercial use", written agreement needed | Do not build |
| Finnhub | Candles are Premium | Delete all data when subscription ends | No sharing data or derived results without written approval | Do not build |
| Stooq | No documented API/quota in terms | Unclear | Redistribution banned without consent (§5.3) | Do not build |
| Alpaca Basic | 200 hist. calls/min, since 2016 | Not clearly granted | "You cannot redistribute Alpaca API data" | Do not build without written clarification |
| Twelve Data Basic (implemented) | 8 credits/min, 800/day | Yes, Internal Use only | Derived only if not reverse-engineerable; public/customer-facing AI is a separate licence class | Keep as fallback, never default |
| Massive Stocks Basic (implemented) | 5 calls/min, EOD, 2y | Yes, own personal non-business use; delete ≤30 days after licence ends | Sharing/app use by others incl. demo/testers needs Business plan; AI/ML training banned | Keep as fallback, never default |

### Adapter built?

No. No additional free provider clearly allows storage + our use, so
per the FRED/Tiingo standard nothing was built. The existing Twelve
Data and Massive adapters stay as extra fallbacks behind
`MarketDataSource`, never default-enabled (`price.provider: none`).

### Warning recorded (existing adapters)

Some price metrics reverse-engineer the close (P/E × EPS, market cap
/ shares), and both providers' free terms are internal/personal-use
only; Massive's own guidance puts demo/tester derived figures in
Business-plan territory. Supervisor/B2 must confirm the demo scope or
get written permission before `PRICE_PROVIDER` is enabled beyond
Sohail's own internal use. Recorded in `data-sources.md` and in the
new setup guide.

### Provider setup guide

`docs/07-delivery/provider-setup.md`: exact signup/key steps Sohail
must do himself for Twelve Data, Massive, BEA, Gemini and Groq (plus
optional BLS), `.env`-only key handling, no billing/card, Pakistan
signup availability unverified on fetched pages, and a post-key smoke
checklist. No new provider from T4 — do not create Alpha Vantage,
Finnhub, Stooq or Alpaca keys for this project.

### Live smoke

**Not done** for any keyed provider. No keys were created or used in
this task; all keyed providers remain fixture-tested only (D98) until
Sohail adds his own keys and runs the smoke checklist.

### Verification

- Gate: `make check` exit 0 before the research commit — backend 1238
  passed, frontend 343 passed, mobile 97 passed, OpenAPI/types drift
  green; re-run before the docs commit. Docs-only change, no test
  weakened or skipped. `backend/uv.lock` untouched. Nothing pushed.

### Files changed

- Research commit `c309c74`: `docs/04-specs/data-sources.md` (v0.4 T4
  terms table), `docs/07-delivery/provider-setup.md` (new).
- Docs commit: this report, `STATUS.md`, `CHANGELOG.md`.

### Assumptions / decisions for Sohail

- FMP excluded from the table: its official terms page was not
  fetched this session (only third-party summaries), so citing it
  would break the fetched-terms-only rule.
- Whether an educational panel demo counts as internal/personal use
  under Twelve Data/Massive free terms is a supervisor/B2 call, not
  assumed here; `PRICE_PROVIDER=none` until then.
- Pakistan signup availability for every keyed provider is
  unverified; if a signup is region-blocked, record it and stop — no
  VPN circumvention.

## T9 — Thesis v2 (2026-12-13)

Status: **done**. Thesis v2 written to
`~/workspace/your_files/fyp-thesis/FYP_Thesis_v2.docx` (outside the repo,
not committed — no thesis docx has ever been tracked here, checked with
`git ls-files`). The original
`FYP_Thesis_8-Chapter_Format-rewritten-2026-12-12.docx` was copied, never
overwritten (md5 unchanged). Nothing pushed, nothing uploaded.
Full paragraph-by-paragraph list with evidence per new number:
`CHANGES_TO_THESIS.md` in the repo root.

### What changed

- Abstract rewritten 675 -> 299 words: problem, approach, built,
  measured (gate at local HEAD `c287c48` not pushed, golden 11/11,
  verifier 104/104 + 20/20 + 9/10 with the wrong-period miss, benchmark
  50/62), main limitations. The long gap list moved to one table,
  Table 7.2 in Chapter 7 (16 rows: item, status, reason, what needed),
  replacing the 11-bullet list.
- Chapter 5: new 5.5.1-5.5.6 for the verified-green night features only
  (alternate same-line tags, evidence export, filing events OBS-001 with
  `TODO(supervisor)`/D102, local adapter not-run, price-terms verdict,
  benchmark/scorer + user-study kit); module table and summary updated.
- Chapter 6: new 6.12.1-6.12.6, one section per evaluation actually run
  (T2 re-measure incl. 9/10 planted + wrong-period gap, T1 coverage
  544/218/18 with zero cells changed, T2 coverage 98/97/99%, T6
  benchmark deterministic 50/62, T5/T7 feature tests) with
  method/conditions/results/limits; user study, frontier/open model,
  real local model and live LLM stated not run with
  `[TO FILL AFTER RUN: path]` placeholders. Local deterministic timing
  (0.023/0.020/0.031 s) now reported with its in-process conditions.
- Chapters 7-8: results/discussion/conclusion/future work updated to the
  same measured numbers and limits; no beats/outperforms/expert-level
  claim added (grep 0 each).
- Stale counts updated everywhere except Table 2.1: gate 1238/343/97,
  HEAD `c287c48`, pre-guard 243/243 replaced by re-measured figures,
  stale 988-key i18n count removed. CI/pushed wording corrected: this
  branch is local, CI has not run on it; Playwright 11 is attributed to
  the T5 commit `9823cb3`, not re-claimed at `c287c48` (T8/T4 were
  docs/kit after the last browser run; verified from the logs, not
  assumed).
- **Table 2.1 left unchanged** as instructed (no official page
  re-verified this session). Its "This project" row still carries
  1128/330/97/11 at `b3a33a3`, CI green, verifier 243/243 pre-guard —
  the only remaining occurrences of those stale strings in v2.
  Decision for Sohail before submission, flagged in
  `CHANGES_TO_THESIS.md`.
- One citation added: [47], a project record for this report and the
  dated `docs/05-quality/` night logs — listed in
  `CHANGES_TO_THESIS.md` for Sohail to verify. No published reference
  was fabricated. Citation check: cited [1]-[47] = listed [1]-[47].
- TOC entries added for the new subsections and Table 7.2; all
  TOC/LOF/LOT page numbers updated from the rendered PDF (227 matched,
  5 wrapped figure captions checked by hand, already correct;
  re-render showed 0 further changes). Abstract now one page, so the
  Table of Contents starts at vi.

### Verification

- Rendered with LibreOffice: 153 -> 161 pages. Words 53,303 -> 57,346.
  Abstract 675 -> 299 words. Markers: 43 `[PLACEHOLDER` -> 38
  `[PLACEHOLDER` + 9 `[TO FILL AFTER RUN`. Docx opens, zip integrity
  OK, 8 chapters in order, references resolve.
- Grep stale in v2: `762` 0, `1a657d4` 0, `safe zone` 0,
  `US equities only` 0, `243 of 243` 0; `1128`/`330 frontend`/
  `b3a33a3` 1 each, all inside unchanged Table 2.1.
- Gate: first `make check` run this task exited 2 with 2 frontend
  failures under parallel load (one 5 s timeout, one element-not-found);
  both files pass in isolation (38/38), so load flakiness, not a code
  change (T9 touches docs only). Re-run alone before the docs commit: `make check` exit 0,
  backend 1238 passed, frontend 343 passed, mobile 97 passed. Backend in that first run:
  1238 passed; mobile 97 passed; frontend 341/343 with the 2 flakes.

### Files changed

- Repo: `CHANGES_TO_THESIS.md` (new), this report, `STATUS.md`,
  `CHANGELOG.md`. Thesis docx outside the repo, not committed.
- `backend/uv.lock` untouched. Nothing pushed.

### Assumptions / decisions for Sohail

- Table 2.1 row update is his call (above). Reference [47] wording is
  his to verify. The thesis still needs supervisor confirmation of the
  eight-chapter structure, B2, B3 and voice, as stated in the text.
- Page numbers are from the LibreOffice render; Word pagination may
  differ by a page in places, so TOC numbers should be spot-checked in
  Word before submission.

## T10 — "What would have to change?" + 10-K Item 1A diff: PARTIAL (A done, B not done)

Status: **T10A done, T10B not done** — tag `night-T10-partial` on the
feature commit `8700476`. Nothing pushed.

### T10A — distance to the set limit (done)

- Every risk finding now carries one `threshold_distances` entry per
  threshold leg of its rule (`ThresholdDistance` contract, computed in
  `m4_risk/domain/threshold_distance.py`, attached in `build_finding` so
  all 8 rules are covered the same way): figure, configured limit,
  absolute gap, gap as a percent of the limit where meaningful (never
  for a zero limit or a count of periods), and above/below/at the limit.
  The contract itself rejects inconsistent shapes (wrong difference,
  wrong direction, a distance with no limit, figures on a no-limit
  entry), so a misleading distance cannot be represented.
- **Every shipped threshold is null** (`config/risk_rules.yaml`, all
  `TODO(supervisor)`), so in the shipped system every threshold leg
  honestly reports `limit_not_set` and the tile reads "the limit for
  this check is not set yet, so no distance can be shown". No threshold
  was invented; distances appear automatically, config-only, once the
  supervisor sets numbers. Other fail-closed states:
  `figure_not_available` (limit set, figure did not compute),
  `not_enough_periods` (RULE-005 history too short for the set count),
  `no_limit_for_this_check` (RULE-006–008 use no threshold). The
  threshold-free legs of RULE-002/004 get no distance entry. A rule
  that could not be judged carries no distances at all.
- UI: "What would have to change?" lines on the web risk tiles and the
  mobile findings list, plain English and Urdu in exact i18n parity
  (`company.thresholdDistance.*`, 18 keys), with a "not advice" note.
  Percent-metric gaps read as percentage points; multiples as ×;
  RULE-005 as falls in a row. No advice/score/ranking/prediction
  wording. Every distance number is backed by a `distance:*` Evidence
  input on the finding.
- Persistence: `risk_findings.threshold_distances` JSON, migration
  `0009_threshold_distances` (new only). Pre-migration databases are
  tolerated (finding still saves, reads return no distances); pre-T10A
  rows store NULL and read back with no distances — the tile then says
  the distance is not available. Never back-filled or guessed.
  OpenAPI + shared types regenerated (the schema split into
  `RiskFinding-Input`/`-Output` because Decimal distance fields travel
  as strings; mobile type updated to `-Output`).
- Tests: 10 new backend (null thresholds show no distance anywhere,
  no-limit rules, above/below/at a TEST-only set limit, maximum leg,
  percent margin + zero-limit percent, figure-not-available,
  margin-pressure period distance + not-enough-periods, Evidence
  backing, contract rejection of dishonest shapes), persistence
  round-trip assertions in the M4 integration flow, 4 new frontend
  (unset limit, set limit with gap + percent, no-limit, Urdu), mobile
  synthetic limit-not-set line asserted in the analysis screen test.
  Set-threshold cases use test-only `ThresholdSet` values; the real
  config stays null.
- Gate before the feature commit: backend 1248 passed, frontend 347
  passed, mobile 97 passed; only the OpenAPI/types drift step failed,
  against HEAD, until the regenerated files were committed (same
  pattern as T5/T7). Fresh full gate on the committed tree is the
  FINAL gate below. `backend/uv.lock` untouched, `.env` untouched.

### T10B — 10-K Item 1A diff: not done

**Not done: reliability not established.** No Item 1A (risk factors)
parser was built and no 5-company reliability evidence was produced,
so per the task rule the feature was skipped rather than shipped
flaky. Item 1A boundaries vary by filer (incorporation by reference,
cross-references to other parts, amended sections), and a wrong
section split would present another section's text as risk-factor
change — exactly the kind of confident wrong evidence this system
must not show. It stays future work: first prove section extraction
on at least 5 companies' real filings with checked boundaries, then
diff deterministically. Recorded here and in `HUMAN_TODO.md`
supervisor/team scope only as a future item, not as built work.

### Files changed (T10A feature commit `8700476`)

- Backend: `contracts/risk.py` (`ThresholdDistance` + field),
  `m4_risk/domain/threshold_distance.py` (new), `outcome.py`,
  `engine.py` (unjudged rule carries no distances), `repository.py`,
  `m2_validation/models/risk_finding.py`, migration
  `0009_threshold_distances`, OpenAPI + generated types, tests.
- Web: `api/types.ts`, `api/client.ts` (fail-closed distance mapping),
  `CompanyThresholdDistance.tsx` + test (new), `CompanyRiskSection.tsx`.
- Mobile: `api/apiClient.ts`, `ThresholdDistanceLines.tsx` (new),
  `FindingsList.tsx`, analysis screen test.
- i18n EN+UR `company.thresholdDistance.*`; docs
  `docs/04-specs/risk-rules.md`, `docs/03-design/database.md`.

### Assumptions / decisions for Sohail

- "Distance" is shown per threshold leg, not as one number per finding:
  RULE-001/003/005 have two legs and a single blended number would hide
  which figure is near which limit (and would look like a score).
- Percent-of-limit is omitted for RULE-005 period counts and zero
  limits, where a percent would mislead.
- Threshold values themselves remain supervisor-owned and unset; T10A
  is the mechanism, ready for the numbers (bundled question in
  `HUMAN_TODO.md` §7).

## FINAL — night run summary (2026-12-13)

Branch `night-run-1`, base tag `before-night-run` at `9d83119`
(= `origin/main` at run start; nothing was fetched, pushed or
uploaded at any point). Every task below is local only.

### Every task: status, commits, tags

| Task | Status | Commits | Tag |
|---|---|---|---|
| T1 metric coverage within D9(b) | Done (partial by design: alternate same-line tags only; golden cells 544/218/18, 0 changed honestly) | `29f12a4`, `d74624d` | `night-T1-done` |
| T2 evaluation re-measurement | Done (no NFR regressed; planted displayed-text 9/10, wrong-period missed) | `4e10aea`, `3eb5177` | `night-T2-done` |
| T3 local LLM adapter | Done (44 fake-server tests; real model NOT RUN — none installed) | `964762d`, `1c41cd6` | `night-T3-done` |
| T6 benchmark + scorer | Done (deterministic 50/62; local/frontier NOT RUN) | `9180a74`, `461172d` | `night-T6-done` |
| T7 evidence bundle export | Done (JSON+CSV, recompute script, raw close withheld) | `1dc603a`, `5c5c60b` | `night-T7-done` |
| T5 filing-event evidence OBS-001 | Done (supervisor approval pending, D102) | `9823cb3`, `6080b11` | `night-T5-done` |
| T8 user-study kit | Done as kit only (no study has run; NFR-6 still BLOCKED, D61) | `72598a7`, `3ef56f4` | `night-T8-done` |
| T4 price-provider terms | Done, research only (no adapter built; B2 stays open) | `c309c74`, `c287c48` | `night-T4-done` |
| T9 thesis v2 | Done (outside repo, original untouched; Table 2.1 unchanged by instruction) | `37efaaa` | `night-T9-done` |
| T10A distance to set limit | Done (all shipped thresholds null → "limit not set yet") | `8700476` + this final docs commit | `night-T10-partial` |
| T10B 10-K Item 1A diff | **Not done: reliability not established** (skipped by design, no flaky feature shipped) | — | (partial tag above) |

Total: 19 commits ahead of `origin/main` after this final docs commit
(17 through T9, + T10A feature, + final docs; counted again at the end
of the run and stated in the handover). Tags: `before-night-run`,
`night-T1-done` … `night-T9-done`, `night-T10-partial`,
`night-run-complete` (on this final docs commit).

### Fresh final gate

Run fresh on the committed T10A tree, HEAD
`8700476dacabd0281c3ee37e8de798b060ddd286` (the final docs commit after
it changes documentation only). Full output:
`docs/05-quality/night-final-gate-2026-12-13.txt`, sha256
`ca26a2bdae759b4aa435b33cdbc6bb6e789f38c4640d44931c962622c1e78b22`.

- `make check` exit 0: backend **1248 passed**, frontend **347
  passed**, mobile **97 passed**, lint/typecheck/import-linter and
  OpenAPI/types drift green.
- Frontend production build exit 0, including the no-sample gate
  ("check-no-sample: OK — no sample data in app source").
- Playwright exit 0: **11 passed**.
- CI has not run on this local branch; these are local results only.
- `backend/uv.lock` was never modified or committed; `.env` was never
  read, printed or modified.

### Assumptions made across the run (consolidated)

- Task texts were the spec for each night task (no separate spec files);
  AGENTS.md/constitution rules won on every conflict, safe option taken
  and recorded per task above.
- Synthetic test data is labelled synthetic/test-only everywhere and was
  never presented as a real result; not-run evaluations (real local
  model, frontier benchmark, user study, live keyed providers, live SEC
  feed for OBS-001) are stated as not run, with no substitute numbers.
- Thresholds, provider choice (B2), LLM/cost (B3), voice, licence and
  OBS-001 scope stay supervisor/team-owned; the run built mechanisms
  and evidence, not decisions. Free-tier price terms are treated as
  internal/personal-use only until B2 confirms demo scope.
- Thesis v2 numbers come only from the dated logs; Table 2.1 was left
  unchanged by instruction even though its counts are stale.

### Needs team decision

- T1 derivation/relabel list (gross profit, operating income, bank
  presentation, D&A, interest proxies, component sums, canonical
  definitions — full list in the T1 section).
- Wrong-period verifier gap: period provenance in Evidence (T2).
- False-premise correction in assistant wording (T6 group C 2/10);
  statement-figure intent gap (5 refusals on answerable questions).
- Saved-analysis ownership scoping for the T7 export when per-user
  saved lists are built (D67); licence choice for code + benchmark.
- Mobile parity phase two (D90): OBS-001 tile, export download, and the
  remaining English catalogue names inside backend prose. (T10A lines
  were built on mobile as well as web.)
- Item 1A diff (T10B) only after a 5-company extraction reliability
  proof; SRS Word sync for T1/T5/T10A documented behaviour.

### Needs supervisor

- OBS-001 approval and scope (D102); risk threshold numbers (all null —
  T10A tiles say "limit not set yet" until set); B2 price provider and
  demo scope before `PRICE_PROVIDER` is enabled; B3 LLM/cost; voice;
  thesis chapter structure (B15) and Table 2.1 row update; user-study
  participants (D61); open-LLM baseline (D60); backup/staging (D63);
  API-key endpoint/TLS/read-login items (D59/D62/D54). Bundled as one
  checklist in `HUMAN_TODO.md` §7.

### Risks and doubts, stated plainly

- Nothing on this branch has run in CI, on Postgres, in Docker, or
  against live providers/SEC with real keys; SQLite + fixture evidence
  only, exactly as each task section states. First live runs may find
  real-feed differences (OBS-001, price/macro/LLM keys, local model).
- The branch is 19 commits of unreviewed-by-a-human work. It is
  gate-green and each task is separately tagged for review or revert,
  but Sohail's diff review (HUMAN_TODO §1) is the real acceptance step,
  and `main` may have moved on the Mac meanwhile.
- Thesis v2 quotes gate counts from before T10 (1238/343/97 at
  `c287c48`); the final gate is 1248/347/97 + Playwright 11. Update
  the thesis if those numbers are quoted at submission.
- Urdu wording for new surfaces (OBS-001, T10A) is drafted, not
  reviewed by a native-speaker supervisor; EN/UR key parity is exact
  and test-pinned, wording quality is a human check.
