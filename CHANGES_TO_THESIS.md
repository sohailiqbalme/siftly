# Changes to thesis v2 (night run T9, 2026-12-13)

Original (never overwritten):
`~/workspace/your_files/fyp-thesis/FYP_Thesis_8-Chapter_Format-rewritten-2026-12-12.docx`
— 153 pages rendered, 53,303 words, 43 `[PLACEHOLDER` markers, abstract 675 words.

New copy edited: `~/workspace/your_files/fyp-thesis/FYP_Thesis_v2.docx`
— 161 pages rendered (LibreOffice PDF), 57,346 words, 38 `[PLACEHOLDER`
markers + 9 `[TO FILL AFTER RUN: ...]` markers, abstract 299 words.
The docx lives outside the repo and is not committed (no thesis docx has
ever been tracked in this repo; checked with `git ls-files`).

Rules kept: 8-chapter structure, IIUI formatting, styles, tables and
numbering kept. Every new number below comes from a log of this night run;
the log path is given per number. Anything not run is stated as not run,
with a visible `[TO FILL AFTER RUN: path]` placeholder. No
beats/outperforms/expert-level claim was added (grep: 0 each). No new
published reference was invented; one project-record reference [47] was
added — Sohail to verify its wording (see References below).

**Decision needed from Sohail — Table 2.1:** left completely unchanged, as
instructed for this task (no official page was re-verified this session).
Its "This project" row therefore still carries the old measured line
(1128/330/97/11 at `b3a33a3`, CI green, verifier 243/243 pre-guard). Those
are the only remaining occurrences of `1128`, `330 frontend` and `b3a33a3`
in v2 (1 each, all in Table 2.1). Everywhere else they were updated.
Sohail should decide whether to update that row before submission; the
current numbers are in the Abstract and Sections 6.1/6.12.

## Evidence index (every new number -> log)

| Number in v2 | Log |
|---|---|
| Gate 1238 backend / 343 frontend / 97 mobile, `make check` exit 0 at the T8/T4 commits, HEAD `c287c48` | `docs/05-quality/night-t8-user-study-kit-2026-12-13.txt`; NIGHT_REPORT T4 section (docs-only after T8) |
| Playwright 11 passed at T5 feature commit `9823cb3` (not re-run at `c287c48`) | `docs/05-quality/night-t5-filing-events-2026-12-13.txt` (also T7 log at `1dc603a`) |
| Golden/NFR-1 11/11, 10 companies | `docs/05-quality/night-t1-nfr1-2026-12-13.txt`, `night-t2-eval-2026-12-13.txt` |
| Golden cells 544 computed / 218 insufficient / 18 not applicable of 780; 0 cells changed; causes 80/51/22 | `docs/05-quality/night-t1-nfr1-2026-12-13.txt`; NIGHT_REPORT T1 |
| Verifier 104/104 backed, 20/20 planted, controls 7/7; timing 0.023s/0.020s/0.031s; fake-adapter cost 0, 487 tokens | `docs/05-quality/night-t2-eval-2026-12-13.txt` |
| Planted displayed-text 9/10, missed `wrong_period`, controls 3/3; reproducibility 5 runs identical | `docs/05-quality/night-t2-eval-2026-12-13.txt` |
| Coverage M3 98% (643/15), M4 97% (657/21), M5 99% (343/5), combined 98% (1643/41); 1142 backend in that run | `docs/05-quality/night-t2-coverage-2026-12-13.txt` |
| Local adapter 44 fake-server tests; real model not run (none installed) | NIGHT_REPORT T3; `docs/05-quality/local-model-check-20261212-204138.txt` |
| Benchmark 65 questions (28/12/10/15); deterministic 50/62 (80.6%), strict 50/62, unsupported 0, abstention 14/14, refusal 5/51 (9.8%), false premise 2/10, Urdu consistency 13/13, groups 25/28, 12/12, 1/7+3 manual, 12/15 | `docs/05-quality/night-t6-benchmark-2026-12-13.txt`; `docs/benchmark/results/` |
| Evidence export 10 backend + 1 frontend tests, tamper flagged, raw close absent | `docs/05-quality/night-t7-export-2026-12-13.txt` |
| Filing events OBS-001, 17 backend + 6 frontend tests, TODO(supervisor)/D102 | `docs/05-quality/night-t5-filing-events-2026-12-13.txt` |
| User-study kit built, 7 targeted tests, synthetic-only verification, no study run | `docs/05-quality/night-t8-user-study-kit-2026-12-13.txt` |
| Price terms verdicts (Alpha Vantage/Finnhub/Stooq/Alpaca do-not-build; Twelve Data/Massive internal/personal-use only), no adapter built, no live smoke | NIGHT_REPORT T4; `docs/04-specs/data-sources.md` v0.4 |

## Changed paragraphs, by location

### Abstract (rewritten, 675 -> 299 words)
Three paragraphs: problem and approach; what was built and measured (gate
at local HEAD `c287c48` not pushed, Playwright 11 at an earlier commit,
golden 11/11, verifier 104/104 + 20/20 + 9/10 with the wrong-period miss,
benchmark 50/62, no unsupported numbers); main limitations (five price
metrics not available, key-blocked model/voice, no real local model, no
user study/frontier/live evaluation, mobile parity/email/backup/staging
unfinished, supervisor confirmation pending). Keywords unchanged. The
long gap list was removed from the abstract; it now lives in Table 7.2.

### Global stale-count and honesty replacements (all chapters except Table 2.1)
- `1128 backend`/`backend 1128`/`1128-test`/`1128 passed` -> 1238 forms;
  `330 frontend`/`frontend 330`/`330 passed` -> 343 forms; HEAD
  `b3a33a3` -> `c287c48` (56 occurrences).
- CI/pushed claims corrected wherever they sat next to the new HEAD: this
  branch is local and not pushed, so CI has not run on it; CI green is now
  attributed only to the earlier pushed code. Playwright 11 is attributed
  to the earlier T5 commit, not to `c287c48`.
- Pre-guard verifier claims (243/243, "not re-measured since the guard")
  replaced with the re-measured 104/104, 20/20 and 9/10 results in
  Chapter 3 (NFR status), Chapter 6, Chapter 7, Chapter 8, Tables 6.1,
  6.5 and 7.1.
- Stale "988 keys" i18n counts removed (new filing-event/export keys were
  added in parity since; no new exact key count is claimed).
- Section 4.12 heading no longer contains its summary sentence; the
  summary is now a normal paragraph under the heading, with the current
  gate wording.

### Chapter 5 (only verified-green features added)
- 5.5 module paragraphs extended: migrations 0007/0008 and the two new
  contracts (twelve contract modules; pre-migration databases tolerated);
  seventh acquisition endpoint (filing events); evidence-bundle export
  pointer; local adapter pointer; price-terms re-check verdict appended
  to the data paragraph.
- New 5.5.1 Alternate same-line filing tags (T1): tags, unit/period
  matching, fail-closed conflicts, source-tag disclosure, two removed
  mislabelling fallbacks, no derivation.
- New 5.5.2 Evidence bundle export (T7): JSON/CSV, login, no user data,
  raw close withheld by contract, recompute script and its price limit,
  saved-list ownership caveat, mobile download gap.
- New 5.5.3 Filing-event evidence OBS-001 (T5): feed-fields only,
  append-only storage, none-found with checked range, observation not a
  risk rule, `TODO(supervisor)`/D102, synthetic tests, no live SEC call.
- New 5.5.4 Optional local language-model adapter (T3): same port, off by
  default, loopback-only, fail-closed wiring, 44 fake-server tests, real
  model not run stated plainly.
- New 5.5.5 Price-provider terms research (T4): four providers checked,
  none clearly allows the project's use, no adapter built, existing
  adapters non-default with internal/personal-use warning, B2 demo-scope
  confirmation needed, no keys, no live smoke.
- New 5.5.6 Benchmark, scorer and user-study kit (T6/T8): what each
  contains; synthetic-only verification; no study has run.
- 5.12 summary rewritten with current gate and pointers to 5.5.1-5.5.6.
- Table 5.2 rows M1, M6, M7, M8, M10 updated for the above.

### Chapter 6 (one section per evaluation actually run; not-run stated)
- Chapter intro and 6.1: current gate with Playwright/CI attribution and
  what `make check` does and does not include.
- 6.2: coverage target now reported as measured (see 6.12.3).
- 6.3: Playwright/production-build/no-sample scope corrected.
- 6.4 totals paragraph and Tables 6.1/6.2/6.5: current counts,
  re-measured verifier row, full-gate row corrected.
- 6.8.1 performance: local deterministic timing measured (0.023/0.020/
  0.031 s, in-process SQLite, seeded companies, no real model); real-model
  timing/cost is a `[TO FILL AFTER RUN: ...]` placeholder.
- 6.8.3/6.9 usability/UAT: kit built, study not run, placeholder updated
  to `[TO FILL AFTER RUN: docs/05-quality/user-study-kit/ ...]`.
- 6.12: objective text updated (benchmark question count met on paper,
  deterministic run only; open-model placeholder in TO FILL form).
- New 6.12.1 Re-measured evaluation (T2): method/conditions, no NFR
  regression, 104/104 with denominator warning, 20/20 + 7/7, blocked
  items unchanged; planted displayed-text 9/10 with the wrong-period gap
  explained; spelled-out-number limit; 5x reproducibility.
- New 6.12.2 Metric coverage (T1): 544/218/18 of 780 before and after,
  zero cells changed and why, live-ingestion gain, synthetic-test limit,
  NFR-1 11/11.
- New 6.12.3 Engine coverage (T2): M3 98%, M4 97%, M5 99%, combined 98%,
  statement counts, three-engines-only limit.
- New 6.12.4 Benchmark (T6): 65-question method, scorer, manual rows;
  deterministic 50/62 (80.6%), abstention 14/14, refusal 5/51 all
  statement-figure, false premise 2/10, Urdu 13/13, one bare-figure Urdu
  answer; no other model run, no comparison claimed.
- New 6.12.5 Feature tests (T5/T7): 17+6 filing-event tests, 10+1 export
  tests, tamper/raw-close/second-user checks, Playwright attribution.
- New 6.12.6 Evaluations that have not run: user study, frontier/open
  comparison, real local model, live timing/cost/Urdu voice — each with
  `[TO FILL AFTER RUN: path]`.
- 6.13 summary rewritten with the same honesty attributions.

### Chapter 7
- 7.2/7.3 results paragraphs: current gate, re-measured verifier,
  wrong-period miss named; user-study/model-comparison placeholder in
  TO FILL form with paths.
- New 7.3.1: plain reading — verifier strong on figures, weaker on
  period labels; benchmark shows coverage limit, not calculation limit.
- New 7.3.2: metric-coverage zero reported plainly; derivation decisions
  listed for the team.
- New 7.3.3: user study, frontier/open/local model and live evaluation
  not run, with TO FILL placeholder and paths.
- 7.4 performance: local timing with conditions; real-model placeholder.
- 7.5 comparison: benchmark built and deterministic run done; still a
  design claim, not a measured model comparison.
- 7.6 discussion: wrong-period hole named as the clearest known checker
  gap; night-run additions listed with limits; B2 demo-scope blocker.
- 7.8: the 11-bullet gap list replaced by one table, Table 7.2
  (16 rows: item, status, reason, what is needed), covering price,
  macro, model/voice, local model, wrong-period, assistant coverage,
  user study, model comparison, unreported lines, peers, OBS-001,
  account features, mobile parity, backup/staging/deployment,
  provisional numbers/decisions, no-source sections.
- 7.9 summary rewritten; Table 7.1 O7/O9 rows updated.

### Chapter 8
- 8.2 summary: night-run additions listed; gate wording corrected.
- 8.3 conclusion: re-measured verifier numbers; benchmark 50/62 with its
  refusal/false-premise limits; B2 demo-scope and real-local-model run
  added to what remains.
- 8.4 contributions: four bullets added — traceable export, dated
  filing-event evidence (TODO(supervisor)/D102), re-runnable benchmark,
  honest not-run states. No overclaim wording used.
- 8.5 limitations: pointer to Table 7.2 added.
- 8.6 future work item 1 rewritten with the T4 verdict (no new adapter;
  keys only after B2 demo-scope confirmation); item 3 extended with the
  local-model benchmark run; item 6 rewritten (user study from the kit,
  model on the benchmark, wrong-period fix or formal acceptance,
  false-premise decision).

### References
- [39] updated to local head `c287c48`, read 2026-12-13, current gate and
  not-pushed/CI wording. Other project-record references now read
  `c287c48` where they state the build state (global HEAD replacement).
- **Added [47] — Sohail to verify:** project record for `NIGHT_REPORT.md`
  and the dated `docs/05-quality/` night logs, branch `night-run-1`,
  local head `c287c48`, read 2026-12-13. Cited in Sections 6.1, 6.8.1,
  6.12.1-6.12.5 and 7.3. No other citation was added; no published
  reference was fabricated. Citation check: cited [1]-[47], listed
  [1]-[47], none missing, none uncited.

### Contents lists
- TOC entries added for 5.5.1-5.5.6, 6.12.1-6.12.6, 7.3.1-7.3.3; LOT
  entry added for Table 7.2. All TOC/LOF/LOT page numbers updated from
  the rendered PDF (227 entries matched to printed page numbers; 5
  figure captions whose text wraps in the PDF — Figures 3.4, 3.5, 3.8,
  3.9, 4.5 — were checked by hand and their numbers were already
  correct). Re-render after filling numbers showed 0 further changes.
  Abstract now fits one page, so Table of Contents starts at vi (was
  vii); List of Figures xi and List of Tables xii unchanged.

## Verification (this session)
- Docx opens (python-docx + LibreOffice render); zip integrity OK;
  8 chapters and all front/back matter headings present in order.
- Pages: 153 -> 161 rendered. Words: 53,303 -> 57,346. Abstract:
  675 -> 299 words. Markers: 43 `[PLACEHOLDER` -> 38 `[PLACEHOLDER` +
  9 `[TO FILL AFTER RUN`.
- Grep stale: `762` 0, `1a657d4` 0, `safe zone` 0, `US equities only` 0,
  `243 of 243` 0. `1128`/`330 frontend`/`b3a33a3` 1 each, all inside
  the unchanged Table 2.1 (decision flagged above).
- Original file untouched (md5 unchanged from before the copy); only
  `FYP_Thesis_v2.docx` was edited. Nothing uploaded, nothing pushed.
