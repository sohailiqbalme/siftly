# Financial Research Register

Only sources already in the repo/docs are cited, plus the well-known
originals named in `docs/04-specs/formulas.md`. No reference, DOI, date or
page number is invented; where the repo summary is second-hand, that is
stated. Classification per Master Prompt v2.0 §6.

| # | Concept / decision | Source (as recorded in repo) | Class | Applicability | Limitation |
|---|---|---|---|---|---|
| R1 | Standard ratio definitions (margins, liquidity, leverage, turnover, valuation) | Graham and Dodd, *Security Analysis* (1934), ref [25] in formulas.md; SEC beginners' guide to financial statements, ref [3] | Established definition / industry convention | US GAAP + IFRS reported lines via same-line tag mapping | Textbook definitions; variants exist — catalogue definition governs |
| R2 | Piotroski F-Score, 9 signals, leverage = long-term debt/average total assets | Piotroski (2000), ref [5] | Published empirical model | Annual statements; needs prior period + reported gross profit | Original population/context differs; adaptation documented in methodology |
| R3 | Altman Z-Score coefficients/zones (1.2/1.4/3.3/0.6/1.0; 1.81/2.99) | Altman (1968), ref [24] | Published empirical model | Non-financial (manufacturing-origin) firms; excluded for Financials | Not a bankruptcy guarantee; total liabilities derived assets−equity (adaptation) |
| R4 | Sloan accrual ratio (NI−OCF)/average total assets | Sloan (1996), ref [4] | Published empirical finding | Annual/quarterly with matched durations | Earnings-quality signal, not proof of manipulation |
| R5 | D103 threshold ranges (liquidity/leverage/coverage/margin bands) | Summarised in `../remediation/closure-d103-threshold-recommendations.md`: Damodaran (NYU Stern) US margins by sector, Jan 2026 data as reported in industry summaries (aggregate net margin 9.74%, 8.56% ex-financials, 5,994 firms); standard benchmark/lender-floor references as summarised there | Industry convention → project-specific screening parameter | Non-financial sectors primarily; Financials excluded from 001/003/004 legs | Second-hand summary — re-verify against primary dataset before thesis citation; rules of thumb, not credit standards |
| R6 | Reported-lines-only, same-line alternate tags (D9(b)) | Team decision; tag map in `config/metrics.yaml` notes / EDGAR parser | Engineering + accounting-integrity choice | EDGAR XBRL (us-gaap, ifrs-full names) | Narrower/broader lines stay `insufficient_data` |
| R7 | Duration/gap/denominator/tax conventions (formula v1.1.0) | RM-06, `docs/04-specs/formulas.md` | Project methodology | All markets via adapters | Legacy duration-unknown rows partially trusted (see limitations) |
| R8 | OBS-001 event definitions (NT forms, 8-K Items 4.01/4.02) | SEC submissions-feed fields as implemented; D102 decision | Regulatory form definition + project parameter (365d) | SEC filers only | Not transplantable to PSX without its own mapping |

Not used as sole justification for any material decision: generic blogs,
previous-agent suggestions, master-prompt initial threshold hypotheses
(investigated, not adopted as-is). Pakistani accounting/sector specifics
(PSX sector list, IFRS presentation in local filings) are **not yet
researched into this register** because the PSX adapter and permission are
pending; no PSX label or convention is invented meanwhile
(`config/sic_sectors.yaml` psx block intentionally empty).
