# 07 — Financial Engine & Data Quality Audit

All 26 formulas (`MET-001`–`MET-026`) live in `backend/app/modules/m3_analysis/domain/` as pure deterministic `Decimal` functions independent of any LLM. Fresh golden test run (`pytest -m golden`): **12 passed in 9.21s** (10 US companies: AAPL, AMZN, BAC, CAT, GE, GOOGL, JNJ, JPM, MSFT, NVDA).

## Cross-Cutting Financial Correctness Bugs (P1)
1. **`AUD-007` — 10-Q YTD Cash Flow Mixing (`edgar_parser.py:412-413`):** `_CASH_FLOW_ITEMS` accept `60 <= days <= 300` preferring longest (`-days`). Q2/Q3 statements therefore store **6-month/9-month YTD cumulative cash flows** alongside **3-month income lines** with no YTD flag. Directly distorts quarterly `MET-014`, `MET-015`, `MET-016` (YTD FCF / 3m revenue), `MET-022` (3m EBIT + YTD D&A), `MET-023` (fallback), `MET-024` (Piotroski), `MET-026` (3m NI − YTD OCF), and `RULE-004/006/007`.
2. **`AUD-006` — Missing Financials SIC Mapping (`config/sic_sectors.yaml:16-18`):** Only 3 `Technology` SIC mappings exist (0 `Financials`). SEC-ingested banks (e.g. JPM, BAC) retain raw SIC descriptions, so `MET-025` Altman Z-Score `exclude_sectors: ["Financials"]` **fails to trigger on real ingested banks**.
3. **`AUD-008` — Trend Period-Type Mixing on DB Reload (`0002_m2_canonical_model.py:194-213`, `m3/repository.py:175-182,216-247`):** `metric_results` has no `period_type` column, so trend reads mix annual and quarterly rows sharing/adjacent by `period_end`.
4. **`AUD-009` — Gap-Period Prior Lookup (`m3/domain/engine.py:44-48`):** `prior = group[index - 1]` / `prior2 = group[index - 2]` performs no continuity check; a missing year silently computes 2-year change as 1-period growth.
5. **`AUD-011` — Unchecked Negative Denominators / Values:**
   - `MET-002` (`growth.py:26-34`): negative prior NI flips growth sign (loss narrowing `-100 → -50` reports `-50%`).
   - `MET-006` (`profitability.py:37-47`): negative NI ÷ negative avg equity reports **positive ROE**.
   - `MET-008` (`profitability.py:63-75`): unclamped `tax_rate` distorts NOPAT; uses ending rather than avg invested capital; no `IC <= 0` guard.
   - `MET-011` (`leverage.py:13-17`): negative equity produces **negative D/E**, which falsely passes `RULE-003` (`D/E > max`).
   - `MET-020`/`MET-021`/`MET-022` (`valuation.py:15-69`): negative EPS, BVPS, EV, or EBITDA emit negative multiples without flagging.
6. **Quarterly Non-Annualization:** Single-quarter flows are unannualized in P/E (~4×), ROE/ROA/ROIC/turnovers/Altman X3 & X5 (~¼×).

## Complete 26-Formula Catalogue
| ID | Name | File:Line | Formula | Unit | Key Edge-Case / Discrepancy |
|---|---|---|---|---|---|
| MET-001 | Revenue growth | `growth.py:13` | `(rev - rev_p) / rev_p` | ratio | Prior=0 guarded; gap-year bug (`AUD-009`); QoQ on 10-Q |
| MET-002 | Net income growth | `growth.py:26` | `(ni - ni_p) / ni_p` | ratio | **Neg prior NI flips sign** (`AUD-011`) |
| MET-003 | Gross margin | `profitability.py:16` | `gross_profit / revenue` | ratio | Reported `GrossProfit` only (D9(b)) |
| MET-004 | Operating margin | `profitability.py:23` | `operating_income / revenue` | ratio | Rev=0 guarded |
| MET-005 | Net margin | `profitability.py:30` | `net_income / revenue` | ratio | Rev=0 guarded |
| MET-006 | ROE | `profitability.py:37` | `ni / avg(eq, eq_p)` | ratio | **Neg NI / neg eq → positive** (`AUD-011`) |
| MET-007 | ROA | `profitability.py:50` | `ni / avg(ta, ta_p)` | ratio | Unannualized on 10-Q |
| MET-008 | ROIC | `profitability.py:63` | `EBIT*(1-tax) / (eq+debt)` | ratio | **Unclamped `tax_rate`**, ending IC, no `IC<=0` guard (`AUD-011`) |
| MET-009 | Current ratio | `liquidity.py:14` | `CA / CL` | × | Not excluded for Financials in `metrics.yaml` |
| MET-010 | Quick ratio | `liquidity.py:25` | `(CA - inv) / CL` | × | `not_applicable` heuristic when `prior is None` (`liquidity.py:29`) |
| MET-011 | Debt-to-equity | `leverage.py:13` | `debt / equity` | × | **Neg eq → neg D/E** (`AUD-011`) |
| MET-012 | Debt-to-assets | `leverage.py:20` | `debt / total_assets` | × | Single-tag D9(b) debt may understate multi-tag filers |
| MET-013 | Interest coverage | `leverage.py:27` | `EBIT / interest_expense` | × | Neg `interest_expense` (credit) inverts sign |
| MET-014 | Operating cash flow | `cash_flow.py:12` | Reported `OCF` | currency | `output_label=provider_retrieved`; YTD on 10-Q (`AUD-007`) |
| MET-015 | Free cash flow | `cash_flow.py:17` | `OCF - capex` | currency | Undocumented `"capex"` alias; YTD on 10-Q (`AUD-007`) |
| MET-016 | FCF margin | `cash_flow.py:27` | `FCF / revenue` | ratio | **YTD FCF / 3m rev on 10-Q** (`AUD-007`) |
| MET-017 | Asset turnover | `efficiency.py:15` | `rev / avg(ta, ta_p)` | × | Unannualized on 10-Q |
| MET-018 | Inventory turnover | `efficiency.py:42` | `COGS / avg(inv, inv_p)` | × | `not_applicable` heuristic when `prior is None` |
| MET-019 | Receivables turnover | `efficiency.py:55` | `rev / avg(rec, rec_p)` | × | Same heuristic when `prior is None` |
| MET-020 | P/E | `valuation.py:15` | `price / (ni / shares)` | × | **Neg EPS → neg P/E** (`AUD-011`); 45d split window |
| MET-021 | P/B | `valuation.py:34` | `price / (eq / shares)` | × | **Neg BVPS → neg P/B** (`AUD-011`); 45d split window |
| MET-022 | EV/EBITDA | `valuation.py:53` | `(price*sh+debt-cash)/(EBIT+D&A)` | × | **3m EBIT + YTD D&A** (`AUD-007`); neg EV/EBITDA |
| MET-023 | Dividend yield | `valuation.py:72` | `dps / price` (or `div/sh`) | ratio | YTD `div_paid` fallback (`AUD-007`) |
| MET-024 | Piotroski F-Score | `named_models.py:42` | Sum of 9 signals (0–9) | points | Signal 5 uses raw `lt_debt < lt_debt_p` (`0<0` → 0); signal 7 unadjusted for splits (`AUD-040`) |
| MET-025 | Altman Z-Score | `named_models.py:76` | `1.2X1+1.4X2+3.3X3+0.6X4+1.0X5` | points | **Financials exclusion fails live** (`AUD-006`); omits NCI |
| MET-026 | Sloan accrual ratio | `named_models.py:121` | `(ni - ocf) / avg(ta, ta_p)` | ratio | **3m NI − YTD OCF on 10-Q** (`AUD-007`) |

## Financial Data Quality & Missingness States
- **Preserved well:** `computed` / `not_applicable` / `insufficient_data`; `events_found` / `none_found` / `not_available`; `CONFLICTING_XBRL_FACT` omits item; `VAL-008` blocks future lookahead dates.
- **Missing-as-zero leak:** `m1/adapters/payload_parsing.py:80-81` (`parse_volume`) converts `None` / `""` to `0` (`AUD-048`).
- **Validation bugs (`AUD-014`):** `DUPLICATE_PRICE_BAR` keys on `(company_id, trade_date)` across all providers/instruments; `VAL-015` flags `>=1000×` swings on volatile signed items (`net_income`).
- **Unsigned line items gap (`AUD-040`):** `UNSIGNED_LINE_ITEMS` (`rules_business.py:16-28`) omits `short_term_debt`, `capital_expenditure`, `dividends_paid`, `depreciation_and_amortisation`.
- **Version drift (`AUD-029`):** `outcome.py:13` sets `FORMULA_VERSION = "1.0.0"` while `config/metrics.yaml:2` sets `version: "0.1.0"`.
