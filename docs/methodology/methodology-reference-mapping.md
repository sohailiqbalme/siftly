# Methodology / reference mapping — Slice C (2026-12-31)

Source of truth read (plain text, read-only): `siftly-master` at `fbf745e`,
`config/metrics.yaml` (formula version 1.1.0, MET-001–MET-026) and
`docs/04-specs/formulas.md` (DOC-FORMULAS v0.2, draft). Reference numbers
[3]/[4]/[5]/[24]/[25] are the SRS/formulas.md numbers. If SRS Word and this
file disagree, SRS Word wins (AGENTS.md rule 7) — report, do not silently fix.

## Reference records

| Ref | Record | Status |
|---|---|---|
| REF-SEC [3] | U.S. SEC, *Beginners' Guide to Financial Statements*, sec.gov investor publication, https://www.sec.gov/investor/pubs/begfinstmtguide.htm (header Feb. 4, 2007; footer last reviewed Feb. 5, 2007) | **VERIFIED unpaginated** 2026-12-31: exact sections "Balance Sheets", "Income Statements", "Earnings Per Share or EPS", "Cash Flow Statements", "Financial Statement Ratios and Calculations" + stable link; no edition/page claimed. Adaptation difference: guide debt-to-equity uses total liabilities vs MET-011 interest-bearing debt only. |
| REF-FASB-CON8 | FASB, *Statement of Financial Accounting Concepts No. 8*, Chapter 4, Elements of Financial Statements (December 2021), official FASB PDF | **VERIFIED unpaginated** 2026-12-31: paragraphs E16 asset, E37 liability, E61 equity, E80 revenues, E81 expenses inspected. Definitions only — Concepts Statements are not authoritative standards; no ASC/IFRS paragraph claimed, no SRS number assigned. |
| REF-SLOAN [4] | Sloan, R. G. (1996). "Do Stock Prices Fully Reflect Information in Accruals and Cash Flows About Future Earnings?" *The Accounting Review*, 71(3), 289–315. DOI: 10.2308/tar-9608042309 | **VERIFIED** (journal/vol/issue/pages from JSTOR-hosted primary PDF header; DOI corroborated by multiple independent listings). Note: one secondary site gave DOI 10.2308/accr.1996.71.3.289 — not used; treat as unverified variant. Adaptation: Siftly uses (net income − operating cash flow)/average total assets, a simplified cash-flow accrual ratio, not Sloan's balance-sheet accrual decomposition — thesis must say "adapted from", not "Sloan's formula". |
| REF-PIOTROSKI [5] | Piotroski, J. D. (2000). "Value Investing: The Use of Historical Financial Statement Information to Separate Winners from Losers." *Journal of Accounting Research*, 38 (Supplement), 1–41. DOI: 10.2307/2672906 | **VERIFIED** (citation/DOI/pages corroborated across listings). Signal 5 in formulas.md is Piotroski's original long-term-debt/average-assets leverage test; signal 7 split limitation is documented in formulas.md RM-06. |
| REF-ALTMAN [24] | Altman, E. I. (1968). "Financial Ratios, Discriminant Analysis and the Prediction of Corporate Bankruptcy." *The Journal of Finance*, 23(4), 589–609. DOI: 10.1111/j.1540-6261.1968.tb00843.x | **VERIFIED** (citation/DOI/pages corroborated; formula Z = 1.2X1+1.4X2+3.3X3+0.6X4+0.999X5, zones 1.81/2.99). Adaptations in formulas.md: X5 coefficient shown as 1.0 (rounding of 0.999 — disclose), total liabilities derived as assets − equity, not applicable to Financials, annual-only. Original sample: publicly held manufacturers — do not claim universal validity. |
| REF-GRAHAM-DODD [25] | Graham & Dodd, *Security Analysis* (1934, per formulas.md) | **BLOCKED for edition/pages**: no edition, publisher, or page was verified in this slice; none invented. Standard-ratio attribution only. Before thesis submission, verify the exact edition actually consulted (or replace with a verified textbook/SEC citation) — do not cite 1934 pages from memory. |

Verified: 3 primary journal records (Sloan, Piotroski, Altman) with DOI+pages;
2 official unpaginated records (SEC guide sections + stable link; FASB
Concepts No. 8 Ch. 4 definition paragraphs). Blocked: 1 book record
(Graham & Dodd edition/pages) and authoritative ASC/IFRS standard paragraphs.
No other book editions/pages are claimed. Catalogue version 1.1.0
(`config/methodology_catalogue.yaml`, checked 2026-12-31).

## Formula → reference map (all 26 metrics in config/metrics.yaml)

| ID | Metric | Formula (formulas.md) | Reference |
|---|---|---|---|
| MET-001 | Revenue growth | (Rev_t − Rev_{t−1}) / Rev_{t−1} | REF-GRAHAM-DODD [25] standard; REF-SEC [3] verified sections; REF-FASB-CON8 definitions |
| MET-002 | Net income growth | (NI_t − NI_{t−1}) / NI_{t−1} | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-003 | Gross margin | Gross profit / Revenue (reported gross profit only, D9(b)) | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-004 | Operating margin | EBIT / Revenue | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-005 | Net margin | Net income / Revenue | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-006 | ROE | Net income / average equity | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-007 | ROA | Net income / average total assets | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-008 | ROIC | NOPAT / invested capital; NOPAT = EBIT×(1−tax rate); ending invested capital (adaptation) | [25] standard; [3] verified sections; REF-FASB-CON8 definitions — adaptation disclosed in formulas.md |
| MET-009 | Current ratio | Current assets / current liabilities | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-010 | Quick ratio | (Current assets − inventory) / current liabilities | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-011 | Debt-to-equity | Interest-bearing debt / equity | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-012 | Debt-to-assets | Interest-bearing debt / total assets | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-013 | Interest coverage | EBIT / interest expense | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-014 | Operating cash flow | Reported figure, not calculated | REF-SEC [3] verified sections; REF-FASB-CON8 definitions |
| MET-015 | Free cash flow | Operating cash flow − capex | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-016 | FCF margin | FCF / Revenue | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-017 | Asset turnover | Revenue / average total assets | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-018 | Inventory turnover | COGS / average inventory | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-019 | Receivables turnover | Revenue / average trade receivables | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-020 | P/E | Price / EPS; EPS = net income / shares | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-021 | P/B | Price / book value per share | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-022 | EV/EBITDA | EV / EBITDA; EV = market cap + debt − cash; EBITDA = EBIT + D&A (reported D&A only) | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-023 | Dividend yield | Dividend per share / price (fallback disclosed in formulas.md) | [25] standard; [3] verified sections; REF-FASB-CON8 definitions |
| MET-024 | Piotroski F-Score | Sum of 9 binary signals (formulas.md) | REF-PIOTROSKI [5] **verified** |
| MET-025 | Altman Z-Score | 1.2X1+1.4X2+3.3X3+0.6X4+1.0X5 (see 0.999 note) | REF-ALTMAN [24] **verified** |
| MET-026 | Sloan accrual ratio | (Net income − operating cash flow) / average total assets (adapted) | REF-SLOAN [4] **verified**, adaptation disclosed |

Counts: 26/26 formulas mapped; 3 mapped to verified primary sources;
22 mapped to [25] standard-ratio attribution (book edition/pages BLOCKED)
plus verified REF-SEC sections and REF-FASB-CON8 definitions;
1 (MET-014) to REF-SEC + REF-FASB-CON8 (both verified unpaginated). Risk rules RULE-001–008 are out of
scope here (config/risk_rules.yaml / risk-rules.md, not enumerated in this slice).

## Methodology notes that must travel with these citations
- RM-06 conventions (formula v1.1.0): explicit duration, no bridged gaps,
  negative/zero denominators fail closed, tax rate never clamped,
  Piotroski/Altman annual-only. Cite formulas.md §RM-06, not the primary
  papers, for these — they are project conventions, not Piotroski/Altman/Sloan.
- Reported-lines-only (D9(b)): no derived gross profit, no relabelled tags.
- Accuracy claims: none. No "over 80%" claim is supported by this mapping;
  evaluation v1 (../evaluation/v1/) scores a deterministic classifier, not
  model accuracy and not human judgement.
