# Tasks: frontend v6

- [x] T01 Spec, plan, tasks (this folder)
- [x] T02 Design tokens + fonts + index.css v6 system (light + dark)
- [x] T03 Leaf mark, ticker tape (real figures / Not available), footer
- [x] T04 Sidebar shell + topbar + command palette + App routing
- [x] T05 Landing page (no FYP identity, no sample data)
- [x] T06 Auth split screen: register/verify/login/forgot/reset
- [x] T07 Onboarding (client state only) + settings/delete/admin
- [x] T08 Market page (Not available sections named)
- [x] T09 Peers page in v6 shell
- [x] T10 Companies list + Company page tabs + evidence trace
- [x] T11 Assistant + Saved in v6 shell
- [x] T12 Sources (truthful licences, BLS/BEA/Treasury) + Search results
- [x] T13 Learn path + lessons from formula catalogue (EN+UR)
  - All 14 lessons completed EN+UR (no remainder): bodies render the
    published catalogue/rules/pipeline/limits unchanged; one
    check-yourself question each; progress device-only
    (siftly-learn-progress), stated on the page. Tap-any-term glossary
    (26 formula + 8 risk-rule terms) on Learn and Docs. Docs contents
    entries are scroll buttons, not hash links (hash routing).
- [x] T14 Docs + Legal (privacy/terms/disclosures) + About + 404/500/maintenance
  - Legal text describes actual behaviour today (httpOnly session
    cookie, device storage listed, no personal data to a model,
    built-in test assistant/voice components, email delivery not
    connected, delete-account + retained audit log). Drafts still
    need team/supervisor review before any public launch (decision
    for T16); pages carry only a plain last-updated date.
  - About = product/method/evaluation targets labelled targets/limits.
    404/500/maintenance routable; error boundary shows request ID
    when the error carries one. Footer + auth terms/privacy links
    land on these routes.
- [x] T15 Mobile tokens/theme/i18n alignment + mirrored screens
  - Mirrored: v6 tokens (mobile copy of the T02 plain values, AA pairs
    pinned by test; shared tokens package is phase two), light-cream
    default + dark-forest toggle in Settings (session-only, no storage
    dependency bundled), every existing screen tokenised (no hard-coded
    hex outside tokens), serif display / system sans / mono figure
    roles via honest platform fallbacks (Playfair/Inter/Plex not
    bundled, no font files added), header leaf + wordmark + EN | اردو
    + honest bell, slim tape (real reported figures via existing
    candidates/search/metrics endpoints, else Not available + Retry;
    never a price), forest bottom tabs Market · Peers · Company ·
    Assistant · More with gold-dot active state, Market (same 8
    Not-available sections/order as web), Peers (selected company,
    median/range only), Company (search, existing analysis + the web
    Not-available list: price, ranges, scores, fair value, analysts,
    ownership, insiders), Assistant/voice (existing screens, choose-a-
    company state), More (Saved, Learn, Docs, Sources, Settings,
    Privacy, Terms, Disclosures, Cover, Account), Saved (fails closed,
    D67), Learn (14 lesson titles/aims), Sources (truthful cards +
    adapter explainer, BLS/BEA/Treasury), Legal (full privacy/terms/
    disclosures text), Settings (theme, language, account, sign out),
    evidence trace as forest-band sheet card. Shared i18n untouched
    (748 keys EN=UR); mobile tests 48 → 66, frontend 258 green.
  - Phase two (exact remainder): onboarding, command palette/search
    pill, auth register/verify/forgot/reset screens (login only, as
    before), landing/cover v6 composition, lesson bodies +
    check-yourself + device progress, peers sector pills + number
    lines + watchlist, company tabs/right-rail composition, saved
    snapshots offline (needs D67 backend), profile edit/delete/admin,
    theme/language persistence, bundled Playfair/Inter/Plex fonts,
    true swipe-up evidence bottom sheet, tape auto-scroll animation
    (horizontal scroll today), splash screen.
- [x] T16 Decisions D84+ (three lists), STATUS, CHANGELOG
  - D84–D92 in all three lists (repo pending-decisions §20, handover
    full list, easy-wording list): v6 supersedes v3 with standing
    rules kept (Sohail's ruling), new-scope surfaces + backend gaps
    (D67/D69/B2/D81 cross-referenced), legal drafts/contact/history
    cascade, device-state only, delete-account password re-entry,
    verify-email session/resend/D-M04, mobile phase-two remainder,
    missing reference image, mobile fonts/tokens copies. STATUS v6
    entry, CHANGELOG Unreleased entry, interface.md updated to v6.
- [x] T17 Playwright smoke extended; production build; make check; grep proofs
  - Smoke rewritten to the v6 shell and extended 8 → 11 tests
    (landing, login gate, peers, company, valuation/evidence tabs,
    assistant, login→onboarding, register→check-email, legal
    privacy, 360px bottom bar, API-failure retry), hermetic mocks,
    11 passed. Found + fixed: login bounce (hashchange gate read a
    stale signed-out ref), two stale architecture invariants pinned
    to v6 reality, i18n Prettier formatting. `make check` exit 0:
    backend 762, frontend 258, mobile 66. Production build passes.
    Grep proofs: no sample/SAMPLE in non-test frontend/src or i18n;
    IIUI/F-23-020/FRED only in tests asserting absence; localStorage
    only preference keys (theme/language/watchlist/learn/onboarding),
    no token storage, no AsyncStorage.
