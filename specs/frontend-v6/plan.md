# Plan: frontend v6

Approach: keep the v3 data layer (`frontend/src/api/client.ts`, one
client, real endpoints only) and screen logic where it is correct;
replace the design system, shell, and page composition. New pages are
new feature folders. One file, one job. Tests travel with every change;
no test is dropped or weakened — a test that asserts v3 look/copy is
updated to assert the v6 equivalent behaviour.

## Phases (each ends green: frontend tests + typecheck + lint)

1. **Foundation + shell.** Shared tokens (`packages/tokens` or
   `frontend/src/theme/tokens.ts` structured for mobile reuse — pick
   the smaller change that mobile can import), fonts (Playfair Display,
   Inter, IBM Plex Mono, Noto Nastaliq Urdu), index.css design system,
   leaf mark, ticker tape (real figures / Not available), sidebar,
   topbar, command palette, footer, App routing for all v6 views
   (existing screens keep working inside the new shell).
2. **Landing + auth.** Landing page (no FYP identity, real company
   screen fragment or Not available, stat band from real counts in
   i18n/docs: 30 companies proposed, 26 formulas, 8 risk rules, 0
   advice), split-screen auth wired to the 12 M11 endpoints,
   onboarding (client state only), settings/delete/admin.
3. **App pages.** Market, Peers, Companies + Company (tabs, evidence
   trace, Not available sections per spec table), Assistant, Saved,
   Sources (truthful licence/limits, BLS/BEA/Treasury naming), Search
   results.
4. **Learn, Docs, Legal, About, system pages.** Learn path structure +
   lessons derived from the formula catalogue (EN+UR, no invented
   claims; remainder recorded honestly), Docs, privacy/terms/
   disclosures drafts, About (product/method/evaluation), 404/500/
   maintenance.
5. **Mobile alignment.** Tokens/theme + i18n parity, mirror screens as
   far as feasible, mobile tests green; report exact parity gap.
6. **Docs + decisions + verification.** STATUS, CHANGELOG, decisions
   D84+ in all three lists, Playwright smoke extended (landing/auth/
   company), production build, `make check`, grep proofs (no sample,
   no FYP identity in UI/i18n, no localStorage tokens).

## Risks

- i18n volume: every new string needs EN + UR; key-equality test
  guards it. Never remove/rename existing keys.
- Existing tests assert v3 copy/classes; update assertions to v6
  behaviour, never delete coverage.
- No Docker/Postgres on this VM; backend untouched, so gate parity is
  the proof. `uv` at `~/.local/bin/uv`; restore `backend/uv.lock`
  after any uv run, never commit it.
- Local commits only. Nothing is pushed; Sohail approves each push.
