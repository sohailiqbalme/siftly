# Round 2 — Phase 04/12 + P01 partials (2026-12-31, cont-i, local only)

Base `e9f779d`. Nothing sent, nothing pushed, ledger not edited, thesis
.docx stays outside Git. Blocked stays blocked; partial is not pass.

## Phase 04 references (P04-042/043/044/045 partials)

Verified from official sources actually opened 2026-12-31:

- **REF-SEC [3]** — SEC *Beginners' Guide to Financial Statements*,
  https://www.sec.gov/investor/pubs/begfinstmtguide.htm (header Feb. 4,
  2007; footer "Last Reviewed or Updated: Feb. 5, 2007"). Status
  `partial_unpaginated` → `verified_unpaginated`: exact sections
  "Balance Sheets", "Income Statements", "Earnings Per Share or EPS",
  "Cash Flow Statements", "Financial Statement Ratios and Calculations"
  plus stable link; no edition/page claimed. Difference recorded: the
  guide's debt-to-equity uses total liabilities, MET-011 uses
  interest-bearing debt only (adaptation already on the record).
- **REF-FASB-CON8** (new, no SRS number assigned) — FASB *Statement of
  Financial Accounting Concepts No. 8*, Chapter 4, Elements of Financial
  Statements (December 2021), official FASB PDF. Definition paragraphs
  inspected: E16 asset, E37 liability, E61 equity, E80 revenues,
  E81 expenses. Accounting **definitions** are now verified (P04-042
  partial); Concepts Statements are not authoritative standards, so
  authoritative ASC/IFRS standard paragraphs remain **BLOCKED**.
- **REF-GRAHAM-DODD [25]** unchanged: edition/publisher/chapter/page/ISBN
  **BLOCKED**, none invented, no lawful alternative presented as the book
  (P04-045 discipline honoured; row not closed).

Catalogue `config/methodology_catalogue.yaml` 1.0.0 → **1.1.0**;
REF-FASB-CON8 mapped to MET-001–MET-023 (named models keep their verified
primary sources). Checker (`scripts/check_methodology_catalogue.py`) now
requires verified-unpaginated references to carry a stable https link,
exact sections and a verified-on date, forbids edition/page/ISBN on them,
and requires every reference on the methodology page and mapping. Two new
negative tests. Synced: `docs/methodology/formula-catalogue.md`,
`docs/methodology/methodology-reference-mapping.md`,
`docs/04-specs/formulas.md`, SRS living copy §6. P04-043 (unpaginated
section + stable link) PASS for REF-SEC/REF-FASB-CON8; P04-046 (same
references in thesis) still PARTIAL — thesis Appendix H now states the
verified/blocked split, bibliography numbering unchanged pending
supervisor format pass.

## Phase 12 thesis + SRS (P12-017/018/019/020/024 partials)

Thesis revised copy outside Git
(`~/workspace/your_files/fyp-thesis/AIDSS_Thesis_revised_2026-12-31.docx`,
sha256 prefix `78b1d8fb300d1a5f`); original closure_v3 preserved
byte-identical (prefix `39dee6f637824856`). Fixes: Appendix H TOC entry
(p. 92, after Bibliography p. 90), Appendix H in its own section with
header "Appendix H — Measured Update (31 December 2026)" (no longer
"Bibliography and References"), footer pagination continuous (92),
List of Figures captions for Figure 5.3/5.4 synced to body captions
"(left)"/"(right)", Appendix H measured paragraph added (SEC/FASB
verification, benchmark re-run, 173 regression tests; migrations
0001–0016). Render inspect outside Git: LibreOffice PDF **108 pages**
(unchanged), TOC page x and Appendix H page 92 visually inspected, no
overflow, LOF xi / LOT xii unchanged. No table/figure added, so LOT/LOF
page numbers stand. Chapter patch register synced
(`docs/thesis/PHASE12_CHAPTER_PATCH_2026-12-31.md`). Still owed before any
supervisor send: signatures, viva, AI-disclosure, bibliography numbering
for new references if the supervisor wants them listed.

SRS living copy §3.10 (§6A) expanded with the top-5 risk table copied
from `docs/06-management/risk-register.md` (RISK-001–005, likelihood/
impact/mitigation/status, no invented numbers). Generator sync AUD-042:
`.src/build_srs.py` searched again (repo, SRS .docx folder, workspace
depth-4 filename search) — **not found**, so AUD-042 stays PARTIAL, no
generator edited, SRS Word file untouched. Sync instructions recorded in
srs.md §6A for when the generator is supplied.

## P01 RM residuals re-proved (P01-039/041/042/043)

- **AUD-005 PASS (re-proved):** `run_deterministic.py --out /tmp/...`
  with dummy GEMINI/GROQ/OPENAI keys in the environment wrote 65 answers
  only to the requested file; metadata `provider_calls=0, tokens=0,
  cost=0, model_adapter=none, execution_mode=deterministic_only`;
  recorded answer sheet/scores sha256 unchanged; re-running to the same
  `--out` is refused (exit 2, history never overwritten).
- **AUD-041 PASS (re-proved):** scorer on the fresh sheet: 62/62
  automatic, 62/62 strict, 0 unsupported numbers, 3 manual rows;
  A05/A11 repeated supported values `unsupported_number_count=0`.
  Wider doc drift remains its own rows, not closed here.
- **AUD-049 PASS (re-proved):** `test_w4_backend_security.py` 18 passed
  under `-W error::DeprecationWarning`.
- **RM-04/05/06 residuals:** `test_rm04_rm05_regressions.py` +
  `test_rm06_rm07_regression.py` + `test_financial_closure.py`:
  **173 passed**. AUD-008/012/025 (RM-04), AUD-013/026/027 (RM-05) and
  AUD-006/007/009/011/029 (RM-06) re-proved in tree. Still **BLOCKED**:
  AUD-024 price-bar prior values not retained row-wise (primary price
  provider TBD, P01-045) and AUD-040 BEA T10101/T20804 live shape (no
  key, P01-046); Postgres trigger execution remains unverified (no
  psql/docker in VM). P01-039 now PASS on this evidence; P01-041/042/043
  stay PARTIAL on the blocked residuals.

## Gates (this slice)

- `make methodology-check` equivalent
  (`backend/.venv/bin/python scripts/check_methodology_catalogue.py`):
  PASS (26 formulas, 8 risk rules, references in sync).
- Targeted pytest: methodology catalogue + benchmark scorer +
  w4 security (with deprecation-as-error) **53 passed**; RM-04/05/06
  targeted **173 passed**.
- Ruff format/check on changed Python, mypy on changed test file: see
  commit message / run summary. Full `make check` / full suites not
  claimed for this docs+checker slice; CI remains the full gate.

Separate verdicts: implementation PASS in checked scope, QA PARTIAL
(blocked rows above), academic PARTIAL (thesis format pass done for
Appendix H; signatures/viva/AI-disclosure owed), publication NOT DONE
(local commit only).
