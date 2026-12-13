# Thesis fix report — v3 alignment run (2026-12-13)

Branch `night-run-1`, HEAD at start `361f579` (gate logs at `29eb59b`).
Nothing pushed. No app code changed. `FYP_Thesis_v2.docx` untouched;
edited copy `~/workspace/your_files/fyp-thesis/FYP_Thesis_v3.docx`
(paragraph-by-paragraph python-docx edit of a copy; styles, numbering,
headings, tables, captions, figures, headers/footers and page fields
preserved; no regeneration from scratch).

## Before / after

| Measure | v2 | v3 |
|---|---|---|
| Pages (LibreOffice PDF) | 161 | 168 |
| Words (paras + tables) | 57,346 | 58,718 |
| Tables | 31 | 32 (new panel Table 7.2) |
| `[PLACEHOLDER` markers | 38 | 38 |
| `[TO FILL AFTER RUN: path]` | 9 | 12 |
| Abstract words | 299 (with HEAD) | 292 (no HEAD) |
| "key-blocked" occurrences | 94 | 3 (Table 7.3 ×2 + 1 cross-ref) |
| Stale strings 1128/1238/c287c48/b3a33a3/243/243 | present | 0 each |

Page growth is the restored RQ1–RQ6, proposal-contribution mapping,
panel Table 7.2 and benchmark method/results. FR-19–24 prose was
condensed in the same pass.

## What was done (A + B + C1–C12)

- **A** `THESIS_CLAIMS_AUDIT.md`: 42 grouped rows covering all 21
  extraction categories (2,361 overlapping raw hits). Match 15,
  Changed 24, Cannot verify 3. Every mismatch fixed in v3 or kept as
  an honest placeholder.
- **B** Approved aim restored; labelled "Approved objectives and panel
  additions" paragraph; O2 stated not demonstrated at scale;
  RQ1–RQ6 restored with status (RQ5/RQ6 unanswered); contributions
  mapped to the proposal's three.
- **C1** Contribution 3: §6.12.4 method + fairness conditions,
  §7.5 deterministic results only, not-run conditions with
  `[TO FILL AFTER RUN: docs/benchmark/…]`.
- **C2** Panel Table 7.2 (FR-15–18 status/evidence/gap), referenced
  from §1.4 and §8.4. Gap list renumbered Table 7.3.
- **C3** One open-item list (Table 7.3, §7.8); past tense elsewhere;
  cross-references instead of repetition.
- **C4** Abstract 292 words, keywords, no HEAD.
- **C5** Verifier 104/104, 20/20, 9/10 with wrong-period miss in
  plain words.
- **C6** §8.3 ends on results + contributions; §8.5 heading fixed;
  §8.6 priorities linked to Table 7.3.
- **C7** FR-19–24 condensed, IDs/statements/use cases/traceability
  kept, no renumbering.
- **C8** FinanceBench scoped + 2023-era paragraph; Table 2.1 our row
  from logs only, other rows unchanged.
- **C9/C10/C11** Overclaim sweep, scope guardrails consistent, one
  term per concept ("evidence trace"; UI "receipt" synonym noted in
  audit A26), duplications/typos fixed, i18n 1027 = 1027.
- **C12** TOC/LOF/LOT page numbers recalculated from rendered PDF;
  abbreviations sorted (+CSV); citations [1]–[47] all present and
  cited; title/approval untouched.

## Verification

- v3 opens in python-docx and LibreOffice; PDF rendered (168 pages).
- Visual check: first page, abstract, TOC, Chapter 2 table area and
  panel Table 7.2 inspected as page images. First render caught a
  bullet-styled panel caption with empty bullets and narrow columns;
  fixed and re-rendered. Figure pages were not separately imaged;
  figures/captions were not moved or renumbered.
- Grep: stale numbers 0 (above); "key-blocked" only in Table 7.3
  plus one §1.5.3 cross-reference; "evidence receipt" 0.
- Gate: md-only repo changes. `make check` run once before the final commit: exit 0
  (md-only changes); gate logs at `29eb59b`
  already prove 1248/347/97/11, evaluation 40, coverage 98/97/99.

## Not decided here (by instruction)

8-chapter structure/titles/order, supervisor items (factual +
TODO(supervisor) only), licence choice, authors/dedication.
No invented numbers or citations. Not-run evaluations stay not run
with `[TO FILL AFTER RUN: path]` placeholders. No new published
reference was added, so there is no new-reference list for Sohail;
references [39] and [47] (project records) were updated to the
`29eb59b` logs and should be checked by Sohail before submission.
