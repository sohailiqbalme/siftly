# Human TODO — thesis v3 (for Sohail / team / supervisor)

Nothing below was decided or filled in by the alignment run.
Placeholders in v3: 38 `[PLACEHOLDER …]` + 12 `[TO FILL AFTER RUN: path]`.

## Supervisor decisions (TODO(supervisor) in thesis)
- 8-chapter thesis structure vs official 6-chapter template (B15).
- Free-data position and demo scope for price adapters (B2) — free
  terms are internal/personal use only; confirm before any demo to others.
- Language-model position (B3) and voice direction/models.
- Risk thresholds RULE-001..005 (null in config), OBS-001 scope/wording
  and lookback (D102), NFR targets, FR-19 login/lockout numbers,
  validation numbers VAL-009/011/012/015, 30-company list (O2),
  sector mappings beyond the 3 Technology seeds.
- User-study recruitment/timing (D61) and baseline setup for the
  unconstrained-model comparison (RQ5 / contribution 3).

## Runs still to do (placeholders name the path)
- Unconstrained/open/frontier model on the 65-question benchmark —
  `docs/benchmark/README.md`, results in `docs/benchmark/results/`.
- User study, 10–15 target users — `docs/05-quality/user-study-kit/`.
- Real local-model run — `docs/07-delivery/local-model-setup.md`.
- Live smoke tests once keys exist: price (Twelve Data/Massive),
  BEA, Gemini/Groq, Groq Whisper; verify Pakistan signup first.
  Record timing, cost and Urdu voice quality after.
- Docker + PostgreSQL re-verify on a Mac at 29eb59b or later.
- Real-browser Urdu RTL check; native review of new-surface Urdu.
- Loaded company/sector count for O2 (record it, or keep O2 as
  not demonstrated).

## Team / Sohail checks before submission
- Read v3 once end to end; check references [39] and [47] wording
  (project records updated to commit 29eb59b logs). No new published
  reference was added in this run.
- Table 2.1 other rows (FinChat, Simply Wall St, BloombergGPT/FinGPT)
  were not re-verified against live pages in this run — re-check
  access dates and claims.
- Figures: wireframes/screenshots from real screens, sequence/activity
  diagrams 3.4/3.5/3.8/3.9 and 4.5/4.6, redrawn ERD/class diagram,
  Appendix C screenshots and code snippets — placeholders kept,
  draw only from real screens/flows.
- Front matter: university monogram, dedication text, external viva
  date, reference [6] year/URL, minimum server size.
- UI wording: thesis uses "evidence trace" throughout; product UI
  also uses "receipt" in places — align UI or accept the synonym.
- Licence choice for the benchmark/repo (none chosen; not decided here).
- SRS Word file sync for night-run behaviour (thesis is not the SRS).
- Push decision: branch night-run-1 is local only; CI has not run on
  it. Push only on Sohail's explicit yes.
