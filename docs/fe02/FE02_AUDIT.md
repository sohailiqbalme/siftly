# FE-02 audit — production frontend, demo retirement, real integration

Baseline: worktree ~/workspace/siftly-frontend-195 at main 59eb74a plus the
uncommitted 195-item demonstration (main.tsx demo switch, features/demo195,
docs/frontend195). Closure-v3 candidate in the main repo untouched.
Protected backend/shared source hashes captured before and after: unchanged.

## What was wrong
- All 195 surfaces were kind-templated demo panels fed by synthetic fixtures
  behind VITE_DEMO_195 and #/demo195/<ID>. That proved rendering, not product.
- Production app underneath already connected real endpoints (auth, search,
  companies, report, peers, risk, evidence, assistant, macro, sources,
  admin users, health) with honest not-available states where contracts absent.

## Repairs in FE-02
1. Demo runtime removed entirely: main.tsx restored, features/demo195 deleted,
   no demo flag, route, fixture, role switcher or sample data in any build.
   Old #/demo195/* bookmarks land on the ordinary not-found page
   (regression test in shell.test.tsx). Production dist grep: zero demo195 /
   DEMO DATA matches. Historical record kept in docs/frontend195.
2. Copy leaks fixed: requirement/decision codes stripped from EN+UR i18n
   (risk-rule sources, headline-tone, fair-value/scores/saved messages).
3. Raw-error paths closed: unknown API error code no longer renders the i18n
   key; Settings no longer renders raw err.message.
4. Accessibility: 404/500 code aria-hidden so headings announce first.
5. Ledger: FE02_COVERAGE.json/.md maps all 195 IDs exactly once.

## Remaining risks
- 103/195 surfaces blocked on missing backend contracts or data decisions;
  they have no navigation shell and show honest unavailable states only where
  a host workflow exists. See FE02_BACKEND_GAPS.md.
- Urdu formula catalogue (names/examples) still English; native review needed.
- Assistant answer live-region, evidence-chip 44px target, input border
  contrast: recorded in ../fe02-evidence-copy-a11y.md, not yet fixed.
- Live company/analysis paths not exercised: no ingested company and SEC
  directory unreachable from this VM; contract + component evidence only.
