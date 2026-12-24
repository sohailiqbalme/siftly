# Thesis Change Register

**Thesis synchronization status: UPDATED 2026-12-24 (new copy; originals
untouched, nothing uploaded/sent/committed).**
`~/workspace/your_files/fyp-thesis/AIDSS_Thesis_updated_2026-12-24.docx`
— 107 pages / 24,529 words (LibreOffice render; word count = paragraphs +
tables), from the 2026-12-23 source (102 pages / 22,487 words). The
2026-12-23 file and all earlier originals were not modified. Styles,
direct formatting, heading/table/figure numbering and captions were
preserved (inserted paragraphs clone neighbouring formatting); TOC, List
of Figures and List of Tables page numbers were recomputed from the
rendered PDF and re-verified after a second render (223 entries changed,
0 unmatched; pagination stable at 107 pages).

## Actual changes applied 2026-12-24

| # | Change applied | Destination |
|---|---|---|
| T1 | Scope separation: RS-1 stated as personal research outside FYP objectives, not a completion blocker; broker partnerships, monetisation, commercial expansion, white-label, investor acquisition and publication excluded from FYP objectives; mandatory O9 evaluation (incl. required baselines, participant study) preserved as FYP obligation | Abstract, §1.4, §1.5.2, §1.5.3, §1.8.1, §1.9, §3.1, §3.3, §4.10.2, §6.12, §6.12.1, Ch.8 (§8.4, §8.6), RTM Table 3.8 RS-1 row, Table 7.5 O9 row |
| T2 | FR-25–FR-30 labelled internally adopted product enhancements proposed for the roadmap, not originally approved requirements; FR-1–24 unchanged; PSX permission requested/pending, no coverage claimed, 5–10 = validation stage, 30/5 sectors = target, neither achieved; scraping confirmation later, official sources/PDFs ground truth (already present, retained) | §1.5.1, §1.5.2, §3.1, §3.6, Table 3.4 priority labels |
| T3 | Financial methodology amendments inserted: reported-lines-only normalisation, durations, standalone-quarter derivation, consecutive-period rule, restatement/cutoff; 26 deterministic metrics, representative formulas, positive-denominator and unclamped-tax-rate guards, decimal arithmetic; Piotroski nine signals (signal 5 = LTD/average assets), Altman non-financial only + 1.81/2.99 as indication, Sloan earnings-quality only; peer median/range ≥3, no ranking; golden independent-calculator validation; version recording. Citations renumbered to thesis list (Sloan [10], Piotroski [11], Altman [12]) | §2.2.1, §2.2.2, §4.4.2, Appendix A text + Table A.1 MET-024/MET-025 |
| T4 | D103 thresholds now project-defined **active** values (threshold version 1.0.0-project-defined): current 1.2, quick 0.8, net margin 0.02, debt-to-equity 2.0, interest coverage 2.0, FCF margin 0.02, declining periods 2; boundary semantics (equality passes, exactly 2 falls fires); Financials excluded from RULE-001/003/004 with explicit not-applicable; not regulatory/supervisor-set/universal standards; false-positive contexts. D102: 365-day filing-observation window, neutral dated evidence, no score, not a ninth rule, "none found in the data checked" | Abstract, §4.4.2, §5.5.1, §5.5.2, §8.3, Appendix B text + Table B.2 triggers, Table D.1 FR-21.3 |
| T5 | Golden AMZN/MSFT/NVDA expected-value changes stated as justified by independent recalculation, owner review pending; MSFT Piotroski 5→6 explained and §7.3.4 updated to "six of nine" | §6.4, §6.7, §7.3.4, §7.8 |
| T6 | Closure-run measured results of 24 Dec 2026 in one pass: backend 1,730 passed / 6 skipped, frontend 382, mobile 112, golden 12 tests (10 fixtures, independent calculator 10/10), benchmark 62/62, false-premise 10/10, unsupported 0, abstention 14/14; stale 1,479/379/111 and 4a096db gate claims removed (4a096db retained only as the 23 Dec repository/capture revision) | Abstract, Project in Brief table, Ch.5 intro, §6 intro, §6.7 + Table 6.1 caption/counts, §7.2, Appendix F, ref [9] date |
| T7 | Open items restated: disposable PostgreSQL 18.7 matrix 77/77 passed (not hosted-production claim; TLS/backup schedule/hosted restore still open), BEA live pending key activation, C03/C06/C08 human sign-off pending, golden owner review pending, native mobile/voice, both-country cohorts, PSX permission pending, competitor study/scraping later, user study + baseline outstanding | Abstract, §3.11.2, §5.6, §6.7, §7.8, Ch.8 |
| T8 | Reference audit: no new references added, none invented; in-text citations resolve to [1]–[21] and every reference is cited (the "[0, 1]" tax-rate interval is not a citation); Damodaran not cited | References, §2.2.2, Appendix A |
| T9 | Front matter otherwise preserved (title, team/reg. numbers, supervisor, O1–O9, 8 chapters); signature/viva/AI-disclosure fields left as in source for the team/department | Front matter |

## Verification performed

- Render: LibreOffice headless PDF, 107 pages A4; abstract, §4.4.2 and
  Appendix A pages visually checked; no blank/overflow pages.
- TOC/LOF/LOT recomputed from rendered headings/captions; second render
  confirmed identical pagination (only the Table 6.1 LOT title updated to
  match its new caption).
- Banned/stale grep over paragraphs + tables: no 1,479/379/111 counts, no
  null/unresolved/unset thresholds, no "supervisor confirms them", no
  "five of nine", no novel/first claims, no production-ready claim, no
  internal AUD-*/RM-* IDs, no TODO/TBD placeholders; buy/hold/avoid appear
  only in negated exclusion wording.
- Citations: [1]–[21] defined, all cited, no unresolved citation.

## Still open (not changed by this pass)

Signatures/viva/AI-disclosure confirmation; golden AMZN/MSFT/NVDA owner
review; C03/C06/C08 human sign-off; BEA key activation + live check; PSX
permission reply; native-device/voice parity; hosted staging/TLS/backup;
both-country cohorts; competitor study and scraping confirmation;
participant study and required baseline. Nothing was uploaded, sent or
committed in this pass.

---

## Previous register (pre-2026-12-24, superseded above)


**Thesis synchronization status: INCOMPLETE.** The thesis .docx was not
edited in this slice (binary outside repo:
`~/workspace/your_files/fyp-thesis/AIDSS_Thesis_updated_2026-12-23.docx`,
102 pages / 22,487 words per owner record, describing 4a096db-era numbers).
This package (`FINANCIAL_METHODOLOGY_AMENDMENTS.md` etc.) is ready to
insert once final committed numbers exist. Never mix uncommitted RM-tree
numbers into a thesis describing `main`.

| # | Change required | Destination (verify heading in docx before inserting) | Source |
|---|---|---|---|
| T1 | Three-scope separation; RS-1/publication/broker removed as FYP objectives | Ch.1 scope (§1.5) + objectives (§1.4) | `../scope/*` |
| T2 | FR-25–FR-30 labelled internally adopted enhancements, not approved amendments; FR-1–24 unchanged | Ch.1 §1.4, Ch.3 requirements (§3.6) | Requirements matrix |
| T3 | Financial methodology amendments (formulas, thresholds rationale, sector applicability, durations, models, OBS-001, precision, golden validation) | Ch.3 methodology + appendix catalogue (see amendments file for exact placement) | `FINANCIAL_METHODOLOGY_AMENDMENTS.md` |
| T4 | D102/D103 as internal team decisions (not supervisor-approved, not universal standards); threshold values = adopted screening parameters, activation state stated honestly | Ch.3/Ch.5 + limitations | `../decisions/FINANCIAL_DECISIONS_V1.md`, `D102_*` |
| T5 | Golden AMZN/MSFT/NVDA changes + MSFT Piotroski 5→6 explanation | Ch.6 evaluation | `../validation/*` |
| T6 | All test/benchmark/coverage numbers refreshed from the final committed tree in one pass | Abstract, Ch.6, Ch.7, references to gate logs | Final `make check` on committed tree |
| T7 | Open items restated: Postgres 18, BEA/live providers, native mobile/voice, user study (D61), baseline (D60), both-country cohorts, PSX permission pending, competitor study/scraping later | Ch.7 limitations / open-items table, Ch.8 | RM final report Table F |
| T8 | Reference audit fixes (verify Damodaran primary source before citing; no invented refs) | References + in-text citations | `THESIS_REFERENCE_AUDIT.md` |
| T9 | Signatures/viva/AI-disclosure fields; duplicate title page; TOC numerals (known minor items) | Front matter | Thesis check 2026-12-22 |

Preserve: registered title, university/department, student names/reg.
numbers, supervisor, approved objectives O1–O9 wording, 8-chapter structure
(supervisor-confirmed per owner record), heading/font/caption/equation/
table/figure numbering, citation format. Internal IDs (AUD-*, RM-*) stay
out of the main narrative; engineering appendix only if needed.
