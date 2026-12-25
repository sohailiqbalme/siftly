# Thesis claims audit — v2 to v3 (2026-12-13)

Scope: every claim category extracted from `FYP_Thesis_v2.docx`
(2,361 raw hits across overlapping categories in the extraction; a single
sentence can appear in several categories). Rows below group those hits
sensibly; the hit count per category is given so no category is silently
dropped. Verified against: gate/evaluation/coverage/benchmark logs
`docs/05-quality/thesis-fix-*-2026-12-13.txt` at commit `29eb59b`,
`docs/benchmark/results/`, the approved proposal, and codebase ground
truth (config, i18n files, routes, tests). Result is one of: **Match**
(v2 already correct, kept), **Changed** (v2 wrong/stale/misleading,
fixed in v3), **Cannot verify** (no evidence in repo; kept as
placeholder/TODO, never invented).

| ID | Location (v2) | Claim | Verified how | Result | Action in v3 |
|---|---|---|---|---|---|
| A01 | Abstract, §1.8, §2.8, Ch4–8 (TEST 51, HEAD 75) | Gate 1238/343/97, Playwright 11 earlier, HEAD c287c48 | thesis-fix make-check/frontend/mobile/playwright logs | Changed | 1248 backend, 347 frontend (59 files), 97 mobile (27 files), Playwright 11 same run, commit 29eb59b, branch night-run-1 not pushed, CI not run |
| A02 | Table 2.1 (TABLE21 8) | 1128/330 at b3a33a3, CI green, verifier 243/243 not re-measured | Same logs; branch state | Changed | Row rewritten from logs only; other rows unchanged except FinanceBench wording (A30) |
| A03 | §6.1, §6.4, tables 6.1/6.2 | Playwright at earlier T5 commit 9823cb3 | thesis-fix-playwright log | Changed | Playwright 11 in recorded gate run; production build + no-sample gate passed |
| A04 | §6.12, §6.12.3 | Coverage run 1142 backend tests, 1643 statements | thesis-fix-coverage log | Changed | 1248 tests; M3 98% (660/15), M4 97% (727/22), M5 99% (343/5), combined 98% (1730/42) |
| A05 | §6.8.1, §7.4 | Timing 0.023/0.020/0.031 s | thesis-fix-evaluation log | Changed | Saved 0.028 s, new 0.023 s, assistant p90 0.033 s; local/SQLite conditions kept |
| A06 | Ch6–7 (VERIFIER 96) | Verifier 104/104, 20/20, 9/10 wrong-period | Evaluation log | Match | Kept; wrong-period miss stated in plain words (correct figure, wrong period label); controls 7/7 and 3/3, reproducibility 5 identical added where relevant |
| A07 | §6.12.4, §7.5 | Benchmark 50/62, 80.6%, no unsupported | Benchmark log + results summary | Match | Kept and completed: abstention 14/14, false-premise 2/10, Urdu 13/13, refusal 5/51, A 25/28 B 12/12 C 1/7+3 manual D 12/15 |
| A08 | §6.12.2, §7.3.2 (GOLDEN 44) | Golden 11/11, 10 companies; 780 cells 544/218/18 | Evaluation log; fixture count | Match | Kept; ceiling caveat kept (21 is max, gross-profit/Piotroski need reported tag) |
| A09 | Throughout (METRIC 73) | 26 metrics, 21 run, 5 price Not available | metrics config | Match | Kept; five named MET-020/021/022/023/025 in §1.4 |
| A10 | §1.4, App B (RULES 100) | 8 risk rules, thresholds provisional | risk_rules.yaml | Match | Kept precisely: RULE-001..005 thresholds null TODO(supervisor); RULE-006/007 directional, RULE-008 data quality; OBS-001 not a 9th rule |
| A11 | §6.7 | Seeded validation 8/8 and 4/4 = 100% | Evaluation/validation tests | Match | Kept, scoped to seeded sets only |
| A12 | §1.4 O2, §6.12 (COMPANIES 28) | 30 companies / 5 sectors / price history implied partly met | companies.yaml (proposed, unapproved); no load count in repo | Changed | O2 stated not demonstrated at scale; candidate list proposed not approved; loaded count placeholder kept |
| A13 | §1.4 O5, §7.8 | Peer engine built | sic_sectors.yaml | Match | Kept with limit: exactly 3 Technology mappings; insufficient peers elsewhere |
| A14 | §1.4 O6, §8.4 | 100% of important numbers traced | Codebase: peer provenance gap; no saved-list route | Changed | 100% wording reported not met for peer figures; no saved-list endpoint (D67) stated |
| A15 | Ch1, Ch3 (FRNFR 336) | FR-1..24, FR-15..18 panel, FR-19..24 additions | Proposal + SRS wording in thesis | Match | Kept; FR-19..24 explicitly not in approved proposal; panel table added (Table 7.2) |
| A16 | §3.7, §6.12 | NFR-1..10 provisional targets | Evaluation log | Changed | Per-NFR recorded position added §6.12: NFR-1 11/11; NFR-2 local only; NFR-3 leg3 blocked; NFR-4 7/7, F08–F10 blocked; NFR-5 7/8 (D59); NFR-6 blocked; NFR-7 26/26, 8/8, Docker blocked on VM; NFR-8 cap 10; NFR-9 cost 0 fake; NFR-10 23 cases 9/9 |
| A17 | §1.4 (DATES 62) | Objective dates Nov 2026–May 2027, build finished Dec 2026 ahead | Proposal dates | Changed | Dates kept as approved targets; "ahead" claim qualified by O2/O9 gaps |
| A18 | Throughout (I18N 90) | "exact parity", duplicated phrase, no key count | packages/i18n leaf-key count; parity test | Changed | 1027 = 1027 keys, parity test named; key parity distinguished from full parity (English names in backend prose/docs, RTL real-browser unverified); duplication removed |
| A19 | Throughout (PROVIDER 353) | EDGAR live; Twelve/Massive built no key; Treasury/BLS keyless; BEA/Gemini/Groq/voice no key; Yahoo rejected; Tiingo backup; FRED excluded | providers.yaml, adapters, terms research | Match | Kept; default price provider none stated; fixture-tested only; Pakistan signup unverified; raw close not displayed |
| A20 | §5.5.4 | Local LLM adapter built | config llm.yaml; not-run log | Match | Kept: off by default, not run, 44 fake-server tests |
| A21 | D-numbers (30) | D54, D59, D61, D63, D90, D102, B2, B3 | pending-decisions | Match | Kept; supervisor items factual + TODO(supervisor); none decided in thesis |
| A22 | Throughout (STATUS 365) | Built/partly/blocked statements | Codebase truth | Changed | Past tense at recorded commit; open items consolidated in Table 7.3, cross-referred elsewhere |
| A23 | §1.3, §2.3–2.7 (FINANCEBENCH 8) | 81% wrong-or-refused | Reference [2] as cited | Match | Kept scoped to GPT-4-Turbo + shared retrieval, 150-question sample of 10,231, other settings better; 2023-era paragraph added |
| A24 | Throughout (OVERCLAIM 11) | Absolute wording (every/never/100%) | Text sweep | Changed | Softened where not literally scoped; no beats/outperforms/expert claim present or added |
| A25 | Throughout (PROGRESS 229) | key-blocked ×94, pending/unfinished tone | Text count | Changed | "key-blocked" now 3 occurrences: Table 7.3 (×2) + one cross-reference in §1.5.3; elsewhere past-tense factual state + Table 7.3 cross-ref |
| A26 | §2.2.1, §2.8 (EVIDENCE 12) | evidence trace ×6 vs evidence receipt ×5 | UI headings use "Evidence trace" | Changed | One term: **evidence trace**, defined once §2.2.1. Note: product UI also uses "receipt" wording in places; thesis synonym note is here, UI alignment is a team item (the archived thesis checklist) |
| A27 | Throughout (PLACEHOLDER 56) | 38 [PLACEHOLDER] + 9 [TO FILL] | Count | Match | 38 placeholders kept; [TO FILL AFTER RUN: path] now 12 (benchmark/user-study/local-model paths made explicit); none filled by invention |
| A28 | Abstract | 299 words with HEAD, progress list | Word count | Changed | 292 words, no HEAD, keywords kept, one Table 7.3 cross-ref |
| A29 | Ch6–8 digits (CH678 334) | All numeric claims | Logs above | Changed | Updated per A01–A16; no other digit claim contradicted logs |
| A30 | Table 2.1 other rows | FinChat/Simply Wall St/Piotroski/BloombergGPT/FinGPT descriptions | Not re-verified against live pages in this run | Cannot verify | Left unchanged (only our row + FinanceBench scope wording updated); re-verify before submission |
| A31 | §1.4 aim/objectives | Aim reworded, evaluate→test, market data conditional | Proposal aim verbatim | Changed | Approved aim restored verbatim; labelled "Approved objectives and panel additions" paragraph |
| A32 | §8.4 | 12 contributions, unmapped | Proposal 3 contributions | Changed | Contributions = proposal 3 with evidence / not measured; supporting features demoted to text |
| A33 | Absent | RQ1–RQ6 missing | Proposal RQ text | Changed | Restored in §1.4 with status each; RQ5/RQ6 not answered |
| A34 | §2.7 | Research gap dropped measurement half | Proposal gap text | Changed | Measurement half restored; gap stated partly closed |
| A35 | §1.5 scope | Universal/any-market vs proposal US-only initial; Yahoo candidate→rejected; licensed→free | Standing team rule; terms research | Match | Kept as deliberate, disclosed deviation; not decided here |
| A36 | §3.6.2 FR-19..24 | Long detail prose, repeated status bullets | SRS IDs/statements | Changed | Condensed; IDs, statements, use cases, traceability kept; no renumbering |
| A37 | §8.3, §8.5 | Bold "what remains" ending; §8.5 heading a sentence | Text | Changed | §8.3 ends on results + contributions; §8.5 heading fixed; §8.6 priority order linked to Table 7.3 |
| A38 | TOC/LOF/LOT/abbrev. | Stale pages, unsorted abbreviations, missing CSV | LibreOffice PDF render | Changed | Page numbers recalculated from rendered PDF; abbreviations sorted, CSV added; Table 7.2/7.3 entries added/renumbered |
| A39 | References [1]–[47] | All cited; [39]/[47] stale gate | Citation scan | Changed | [39]/[47] updated to 29eb59b logs; no new published reference added; [6] placeholder kept |
| A40 | Figures 3.4/3.5/3.8/3.9/4.5/4.6, wireframes, screenshots, ERD/class redraws | Placeholder figures | No source files supplied | Cannot verify | Placeholders kept exactly; listed in the archived thesis checklist |
| A41 | Docker/Postgres, live providers, real-browser Urdu, email delivery | Claimed pending/unverified | No run evidence in repo | Cannot verify | Kept not-run/unverified with placeholders; no claim upgraded |
| A42 | Title/approval/dedication/authors | Front matter | Instruction: untouched | Match | Untouched |

## Counts

- Rows: 42 grouped rows covering all 21 extraction categories
  (TEST, HEAD, METRIC, GOLDEN, VERIFIER, RULES, COMPANIES, FRNFR,
  DATES, I18N, PROVIDER, DNUM, STATUS, FINANCEBENCH, OVERCLAIM,
  PROGRESS, EVIDENCE, PLACEHOLDER, TABLE21, ABSTRACT, CH678).
- Match: 15 rows. Changed in v3: 24 rows. Cannot verify: 3 rows
  (A30, A40, A41) — kept as placeholder/unchanged, listed for Sohail.
- Stale-string grep on v3: `1128` 0, `1238` 0, `c287c48` 0,
  `b3a33a3` 0, `243/243` 0, `evidence receipt` 0,
  `in exact parity in exact parity` 0, `key-blocked` 3
  (Table 7.3 ×2 + one §1.5.3 cross-reference).
