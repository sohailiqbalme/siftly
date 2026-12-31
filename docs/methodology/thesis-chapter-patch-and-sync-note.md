# Thesis chapter patch + docs sync note — Slice C (2026-12-31, nothing sent)

## Latest thesis copies located (~/workspace/your_files/fyp-thesis/)
- Latest by timestamp: `AIDSS_Thesis_closure_v3_2026-12-24.docx`
  (2026-12-24 17:02 UTC), after `AIDSS_Thesis_updated_2026-12-24.docx`
  (2026-12-24 14:02 UTC). Older: updated 2026-12-23, updated 2026-12-22,
  FYP_Thesis_v3.docx (2026-12-13), v2, 8-chapter formats (2026-12-12).
- These predate the 2026-12-25–27 frontend pushes and main `fbf745e`
  (CI red at last record: playwright, frontend-and-mobile, secret-scan).
  Do not mix Slice C / fbf745e numbers into a thesis describing an older
  main without re-checking every number. Nothing was sent to anyone.

## Patch (apply to the 2026-12-24 closure_v3 copy as a NEW versioned copy,
## e.g. AIDSS_Thesis_closure_v4_2026-12-31.docx — do not overwrite v3)
This slice delivers the patch text only; the .docx binary was not edited
(execution-risk check on the source tree; see SLICE-C-REPORT.md).

1. Methodology chapter — formula references: replace any bare
   "Graham and Dodd (1934)" page/edition citation with the mapping in
   `methodology-reference-mapping.md`: 22 standard ratios attributed as
   standard ratios [25]+[3] with edition/pages BLOCKED until the consulted
   edition is verified; MET-014 to SEC guide [3] (web guide, access date,
   no page). Insert verified primary citations verbatim:
   - Piotroski (2000), J. Accounting Research 38(Suppl.), 1–41, DOI 10.2307/2672906.
   - Altman (1968), J. Finance 23(4), 589–609, DOI 10.1111/j.1540-6261.1968.tb00843.x;
     disclose X5 coefficient 0.999 vs 1.0 rounding, derived total
     liabilities, Financials exclusion, manufacturer-sample limit.
   - Sloan (1996), Accounting Review 71(3), 289–315, DOI 10.2308/tar-9608042309;
     state Siftly's ratio is adapted (cash-flow accruals), not Sloan's
     balance-sheet decomposition.
2. Evaluation section — add, with exact scope: "Evaluation set v1.0.0:
   1,348 distinct template-generated questions (26 metrics × 8 intents ×
   English/Urdu, plus not-applicable and unknown-company items), frozen
   rubric RUBRIC-V1, held-out split 294 / dev 1,054. An offline
   deterministic keyword classifier scored 1,348/1,348 against expected
   behaviour classes. This is a template/classifier sanity check only:
   no LLM was scored and no human ratings were collected. Assistant
   quality and any accuracy-over-80 claim remain not measured."
   Do not present 100% as assistant/model accuracy.
3. Limitations — keep/strengthen: both-country cohorts unverified, native
   mobile/voice parity unverified, RS-1/baseline/user study not run,
   competitor study/scraping later (not approved), PSX data not licensed,
   price provider TBD, signatures/viva/AI-disclosure pending.
4. Bibliography: 3 verified entries above; SEC guide as web source with
   access date; Graham & Dodd entry flagged "edition to verify" or removed
   in favour of verified sources — never invented pages.

## Docs sync note (repo docs vs thesis vs SRS)
- formulas.md is DOC-FORMULAS v0.2 *draft*, last_updated 2026-12-06, yet
  contains RM-06 v1.1.0 (2026-12-23) — bump version/date/owner on next
  approved edit; thesis should cite formula version 1.1.0, not doc v0.2.
- AGENTS.md "If you change X" table: formula change ⇒ formulas.md + golden
  tests + RTM. This slice changed no formula, so no golden/RTM update is
  due; reference mapping is additive documentation.
- STATUS.md / CHANGELOG.md updates are due for any landed task per
  AGENTS.md, but this slice is uncommitted in a standalone directory
  (no worktree/commit/push) — update them only when/if Sohail approves
  landing, naming the exact files.
- Evaluation set location on landing (proposed, needs approval + spec per
  AGENTS.md "no spec, ask first"): `evaluation/v1/` as delivered here.
