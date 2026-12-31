# Thesis chapter patch — Phase 12 (2026-12-31, nothing sent)

## Source identity (P12-001)

Latest editable thesis outside Git, by timestamp and register:
`~/workspace/your_files/fyp-thesis/AIDSS_Thesis_closure_v3_2026-12-24.docx`
(2026-12-24 17:02 UTC, 2,283,545 bytes, sha256 prefix `39dee6f637824856`).
Title page and core properties agree: *AI-Based Investment Analysis and
Decision Support System*; authors Sohail Iqbal, M. Umar Hassan, Farhan Abid,
Ubaid Azam; supervisor Dr. Jibran Mir, IIUI. Eight chapters, Appendices A–G,
846 non-empty paragraphs, 31 tables. The 2026-12-24 updated copy
(14:02 UTC) and all earlier originals were preserved untouched.

## Revised copy (P12-002)

A new versioned copy was created **outside the repo** (never committed):
`~/workspace/your_files/fyp-thesis/AIDSS_Thesis_revised_2026-12-31.docx`.
It is the closure_v3 file plus one appended **Appendix H — Measured update
(31 December 2026)** and updated core-property comments. No chapter text,
numbering, captions, or references were rewritten in this pass, so the
existing TOC/LOF/LOT page numbers for Chapters 1–8 and Appendices A–G stay
valid; Appendix H is not yet in the TOC and must be added (with a full
TOC/LOF/LOT refresh) in the final formatting pass before any supervisor
send. Nothing was sent, uploaded, or committed.

## Appendix H text (as inserted; measured only, P12-015/P12-021)

- Evaluation v1 re-run 2026-12-31: 1,348 distinct template-generated
  questions (dev 1,054 / held-out 294; English 674 / Urdu 674), frozen
  rubric RUBRIC-V1, manifest sha256 verified against the question file.
  Offline deterministic keyword classifier: 1,348/1,348 against expected
  behaviour classes. Template/classifier sanity only — no LLM scored, no
  human ratings, not assistant accuracy; any accuracy-over-80 claim remains
  **not measured**. The ≥95% relevant-and-correct gate is not measurable
  without human/LLM relevance judgement and is reported blocked, never
  fabricated.
- Interface inventory 2026-12-31: 50 API paths / 57 operations, 22 database
  tables, migrations 0001–0015, English/Urdu i18n key parity 1,922/1,922
  with no missing or empty strings.
- Still blocked/open, unchanged: PSX data not licensed (undertaking answer
  awaited; no scraping/collection without authorization), primary price
  provider TBD (free providers only, Tiingo backup only), book-page
  citation verification blocked on a lawfully accessible edition, native
  Android/iOS device and screen-reader evidence not produced, both-country
  cohorts unverified, participant user study and required baseline not run,
  signatures/viva/AI-disclosure pending. No user study, survey, approval, or
  production readiness is claimed.

## Chapter-by-chapter verdict (P12-003–P12-020)

| Rows | Verdict | Evidence / limit |
|---|---|---|
| Abstract, objectives/scope, literature, requirements, use cases (003–007) | PASS (as-is) | 2026-12-24 register T1/T2/T9; scope separation and FR-1–24 unchanged already applied |
| Architecture, data model, workflows, algorithms/formulas, retrieval, security, UI (008–014) | PASS with Appendix H | Register T3/T4; formula citations Piotroski/Altman/Sloan verified, Graham & Dodd edition/pages still blocked |
| Testing/results (015) | PARTIAL | Appendix H adds 2026-12-31 measured items only; full test-count refresh must come from the final committed tree in one pass |
| Discussion/limitations/future work (016) | PASS with Appendix H | Blocked list restated; RS-1/commercial scope stays outside FYP objectives |
| Appendices/bibliography (017) | PARTIAL | References [1]–[21] all cited (register T8); Appendix H added, TOC entry pending final format pass |
| Template/pagination/captions (018), TOC/LOF/LOT (019) | PARTIAL | Preserved from closure_v3; Appendix H TOC entry + refresh still owed before send |
| Render inspect (020) | See QA report | LibreOffice PDF render of revised copy, page count + spot inspection recorded in `docs/qa/phase11-13/P12_DOCS_AND_THESIS_REPORT.md` |
| No fabrication (021) | PASS | No invented studies/surveys/approvals/readiness anywhere in Appendix H or this patch |

Historical registers (`THESIS_CHANGE_REGISTER.md` etc.) are preserved; this
file supersedes only the "patch text only, .docx not edited" state recorded
in `docs/methodology/thesis-chapter-patch-and-sync-note.md` (P12-038/P12-039).
Private thesis material stays outside Git.
