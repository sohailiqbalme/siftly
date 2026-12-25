# FE-04 findings (F01–F12)

Baseline: `e7b4494bd7086b4816768ea77dd59997868ddff1` (origin/main at FE-04
start). All file/line references below were verified against that tree on
2026-12-25; they will drift as the code fix lands and must be refreshed with
the after-proof. Status for every finding is **IN_PROGRESS**: reproduced by
code inspection (and, where noted, by `validate_inventory.py` placeholder
detection) on the baseline, fix owned by the frontend code worker, no
after-proof claimed yet. "Before proof" is the baseline evidence; "After
proof" stays `PENDING` until a regression test or capture exists.

Reproduce the machine-checkable subset any time:

```sh
python3 docs/fe04/validate_inventory.py --spec <path-to-FE-04-spec.md>
# baseline result: structural checks PASS, 13 placeholder FAILs, exit 1
```

## F01. Replace generic task behavior — IN_PROGRESS

- **Severity:** High. All 105 WORK surfaces share one renderer, so unrelated
  jobs (document viewer, report builder, recovery) present the same form
  and empty table; a different heading is the main difference.
- **Current refs:**
  `frontend/src/features/shell/workspace/SurfaceShell.tsx:7-10` (shell
  contract comment), `:53-69` (same chrome + unavailable panel for every
  surface), `:79-204` (registry-driven filter form), `:206-230`
  (registry-driven results table);
  `frontend/src/features/shell/workspace/surfaces.ts:4-13` (registry schema:
  `fields`/`columns`/`primary` dictate the UI), 105 entries from `:15`;
  `frontend/src/features/shell/workspace/FamilyWidgets.tsx:241` (`return
null` for every surface without a special case);
  `frontend/src/features/shell/workspace/WorkspaceScreen.tsx:74-84` (every
  surface rendered through `SurfaceShell`, keyed remount by slug).
- **Reproduction:** Open two same-family WORK routes (e.g.
  `#/workspace/document-viewer` and `#/workspace/historical-snapshots`):
  both show unavailable panel → generic fields → empty table → next-step
  panel. Validator FAILs: `SurfaceShell.tsx:66,67,89,212,222`.
- **Cause:** FE-03 registry-driven shell; `FamilyWidget` special-cases only
  dashboard, market-calendar, screener-kind, report builder/customization,
  exposure-map/heatmap/price-volume, offline-recovery, contact-support and
  movers (`FamilyWidgets.tsx:38,67,87,119,150-154,187,198,218`).
- **Fix required (spec §F01):** Purpose-specific components/typed state per
  workflow; registry describes discovery/capabilities only; remove unrelated
  controls; integrate into normal navigation with the directory secondary;
  preserve deep links and role gates.
- **Before proof:** Validator placeholder FAILs above; code refs.
- **After proof:** PENDING — test that switching same-family entries changes
  the actual task/controls and primary interaction on both.

## F02. Make Apply perform a real operation — IN_PROGRESS

- **Severity:** High. Apply changes no query, result or view; a user can
  believe a screen/filter ran when nothing happened.
- **Current refs:** `SurfaceShell.tsx:29` (`applied` boolean), `:83-87`
  (submit only `setApplied(true)` when range/required checks pass), `:151`
  (status line), `:170-181` (primary action permanently `disabled` with
  gated note); copy at `packages/i18n/src/en.json:1913`
  ("Choices updated on this page. No service was called…") and `:1898`.
- **Reproduction:** On any WORK surface fill the fields, press Apply: only
  the status text changes; the results table stays the same empty state and
  no request is issued. Validator FAIL: `SurfaceShell.tsx:29`.
- **Cause:** Boolean-only submission with no typed draft/applied state, no
  normalized validation result and no measurable effect.
- **Fix required (spec §F02):** Typed draft vs applied state, dirty derived
  from last accepted baseline, valid action updates a supported query /
  authorized complete result set / actual view / editable validated
  configuration; where the service is missing use a precise label (e.g.
  "Review filters") with a real review step; never imply full-market
  coverage from one page; cancellation and failure preserve values.
- **Before proof:** Code refs; validator FAIL `SurfaceShell.tsx:29,173`.
- **After proof:** PENDING — invalid/valid submission, observed query or
  result change, reset, back navigation, rapid change, cancellation,
  failure; no unsupported request or success message.

## F03. Build a real screener rule editor — IN_PROGRESS

- **Severity:** High. The screener is the flagship discovery workflow and
  its rules are not user-chosen.
- **Current refs:** `FamilyWidgets.tsx:23` (`rules` is `string[]` starting
  `["metric"]`), `:87-117` (screener widget), `:93` (key
  `` `${rule}-${index}` `` — identity shifts on removal), `:97-104` (remove),
  `:108-114` (add), `:111` (`r.length % 2 ? "sector" : "yield"` — field
  alternates by array length). No operator, value, unit or group editor
  exists in the widget; numeric bounds live only in the generic shell form
  (`SurfaceShell.tsx:32-44` minimum/maximum range check).
- **Reproduction:** Open `#/workspace/advanced-screener`, click "Add rule"
  repeatedly: rules alternate sector/yield regardless of user intent; no
  value can be entered for a rule. Validator FAIL:
  `FamilyWidgets.tsx:111`.
- **Cause:** Placeholder rule list from FE-03; no typed rule model.
- **Fix required (spec §F03):** Stable rule identities, user-selected
  documented fields/operators/values/units, type-specific editors,
  AND/OR and ranges only where honorably supported, validation for missing
  operands / reversed ranges / incompatible types / precision /
  contradictions / empty groups, configured vs executable distinction.
- **Before proof:** Code refs; validator FAIL above.
- **After proof:** PENDING — multiple user-chosen rules in non-default
  order, edit/remove a middle rule without shifting others, decimal and
  inverted-range validation, legal zero preserved, filters restored, exact
  supported query verified, no invented counts where unavailable.

## F04. Replace misleading test criteria — IN_PROGRESS

- **Severity:** High. The suite certifies the placeholder behavior F01–F11
  must remove, so green tests currently argue against the fix.
- **Current refs:**
  `frontend/src/features/shell/workspace/workspace.test.tsx:42-60` (every
  surface must contain "This service is not connected yet", a table, an
  input and a disabled button; uniqueness signature at `:53-55` includes
  the heading text), `:32-40` (structural 105/unique checks — keep),
  `:81-93` (screener add-rule and range tests), `:125-134` (offline and
  required-field tests asserting current generic behavior).
- **Reproduction:** Read `:42-60`; then note FE-03 QA claimed these as
  proof of "distinct task layout" (`docs/fe03/FE03_QA.md:2`).
- **Cause:** Structural/render-presence assertions substituted for task
  assertions.
- **Fix required (spec §F04):** Keep registry size/unique ID/unique slug as
  structural tests only; per item, arrange a precondition, act via
  accessible controls, assert observable result or service request, plus an
  adverse path and recovery; restricted views tested for router denial and
  authorized component behavior separately; confirm tests catch a broken
  interaction (pre-fix failure or safely reverted mutation).
- **Before proof:** Test file refs above.
- **After proof:** PENDING — new task tests named per row in
  `FE04_COVERAGE.json` (`test_names`), with pre-fix failure evidence.

## F05. Prevent lost edits — IN_PROGRESS

- **Severity:** High. Unsaved work is silently discarded on most exit paths.
- **Current refs:** `SurfaceShell.tsx:31` (`dirty` = any non-empty value,
  not a baseline comparison — re-typing the original value still counts
  dirty, and a prefilled-then-cleared form counts clean), `:56-58` (Back
  navigates unconditionally), `:247-251` (related links navigate
  unconditionally), `:156-169` (the only confirm dialog is reached from
  Reset, not from navigation), `:182-202` (confirm dialog: no focus
  containment/Escape/restoration visible in the markup);
  `WorkspaceScreen.tsx:74-77` (`key={surface.slug}` remount discards state
  on surface switch). No `beforeunload`/`hashchange`/`popstate` handler
  exists under `frontend/src/features/shell/workspace/` (grep, baseline:
  no matches).
- **Reproduction:** Type a note on `#/workspace/notes`, click Back or a
  related link: navigation happens with no prompt and the text is gone.
  Validator FAIL: `SurfaceShell.tsx:31`.
- **Cause:** No single navigation policy; dirty state is presence-based;
  hash-router transitions are not coordinated with the keyed remount.
- **Fix required (spec §F05):** One unsaved-changes policy covering Back,
  sibling/related links, sidebar, search, browser Back/Forward, issuer
  switch and reload; intercept only genuine unsaved work; keep-editing
  restores focus and fields; discard navigates once; save success clears
  dirty, failure retains edits; native unload warning only for genuine
  unsaved changes; accessible dialog semantics.
- **Before proof:** Code refs; grep result above.
- **After proof:** PENDING — each dirty exit route × both decisions,
  successful/failed save, clean screens navigate normally.

## F06. Correct financial and decimal input semantics — IN_PROGRESS

- **Severity:** Medium. Wrong step/precision handling rejects or mangles
  legitimate financial thresholds and accepts fractional quantities.
- **Current refs:** `SurfaceShell.tsx:107-120` (`minimum`/`maximum`/
  `quantity`/`value` all render `type="number" inputMode="decimal"` with no
  `step`, `min` or `max` — browser default step=1 makes decimal thresholds
  step-invalid in some browsers while quantity accepts fractions),
  `:32-44` (`Number(...)` coercion for the range check; blank handled only
  there), `:121-137` (email/text branches). No typed field schema exists;
  `surfaces.ts:10` fields are bare strings.
- **Reproduction:** On `#/workspace/screener` enter minimum `0.5` /
  maximum `2.25` and submit in a browser enforcing step validity; on a
  quantity field enter `1.5` and observe it accepted.
- **Cause:** Field kind is inferred from the field name in the shell; no
  documented per-field constraints.
- **Fix required (spec §F06):** Typed schema distinguishing decimal
  thresholds, currency, percentages, quantities, dates, identifiers and
  integer counts; `step`/`min`/`max` from documented constraints
  (`step="any"` only where arbitrary decimals are valid); blank never
  coerced to zero; raw string preserved until validated; existing financial
  formatting/precision rules reused, calculation logic untouched.
- **Before proof:** Code refs above.
- **After proof:** PENDING — keyboard/touch decimal thresholds, zero,
  inappropriate fractional quantities, signed/boundary/empty-optional and
  locale parsing tests.

## F07. Implement genuine recovery — IN_PROGRESS

- **Severity:** Medium. "Retry" can report online while the service is
  still unreachable, and a healthy browser is presented as recovery.
- **Current refs:** `FamilyWidgets.tsx:25` (initial `navigator.onLine`),
  `:28-36` (online/offline listeners), `:187-196` (offline-recovery widget;
  retry at `:191` only re-reads `navigator.onLine`); copy
  `packages/i18n/src/en.json:1924` ("You are back online."). The authorized
  health check already exists but is unused here:
  `frontend/src/api/client.ts:1371-1373` (`getHealth()` →
  `GET /api/v1/health`).
- **Reproduction:** Open `#/workspace/offline-recovery` with the backend
  stopped but the browser online: status says online; retry changes
  nothing and calls nothing. Validator FAILs: `FamilyWidgets.tsx:29,191`.
- **Cause:** Connectivity hint treated as service truth; no health/read
  revalidation, no offline-vs-unreachable-vs-session-vs-permission split.
- **Fix required (spec §F07):** Retry checks the existing authorized health
  or relevant read operation via the established client; distinguish
  offline / unreachable / expired session / denied / provider unavailable /
  revalidated; preserve permitted unsent input in memory; no overlapping
  retries, no write replay, cached dates stay visible.
- **Before proof:** Code refs; validator FAILs above.
- **After proof:** PENDING — online-but-service-down, offline, timeout,
  reconnect, unauthorized, cancellation, rapid repeated retry.

## F08. Prevent stale applied status — IN_PROGRESS

- **Severity:** Medium. The "applied" confirmation survives edits to some
  field types, so the status can describe values no longer on screen.
- **Current refs:** `SurfaceShell.tsx:29` (`applied` boolean), `:96-99`
  (textarea clears it), `:101-106` (date/expiry does **not** clear it),
  `:116-119` (number clears it), `:121-127` (email does **not** clear it),
  `:132-135` (text clears it), `:151` (status rendering). There is no
  `select` rendering in the shell at all, and grouped criteria in
  `FamilyWidgets.tsx:87-117` / section order in `:119-148` never touch the
  shell's applied state.
- **Reproduction:** On `#/workspace/contact-support` fill topic/email/
  message, Apply, then change only the email: "Choices updated…" stays.
  Same for a date field on e.g. `#/workspace/personalized-feed`.
- **Cause:** Per-branch `onChange` handlers; two branches forgot
  `setApplied(false)`; no single state transition.
- **Fix required (spec §F08):** One transition for every field type
  (date, expiry, email, text, textarea, select, grouped criteria, numbers);
  late responses for old input must not mark new values applied; edited /
  validated / pending / applied / persisted kept distinct.
- **Before proof:** Branch-by-branch refs above.
- **After proof:** PENDING — change each field type after submission,
  return to prior value, reset, late response, surface switch.

## F09. Correct contact copy behavior — IN_PROGRESS

- **Severity:** Medium. Copy can grab the wrong textarea, copy empty text
  and still claim success, and keep claiming it after edits.
- **Current refs:** `FamilyWidgets.tsx:198-216` (contact-support widget),
  `:205-208` (`navigator.clipboard?.writeText(document.querySelector(
"textarea")?.value ?? "")` — first textarea in the document, empty string
  on absence, success sets `copied`), `:213` (success line; never cleared
  on edit because the message field lives in `SurfaceShell.tsx:92-100`, a
  different component), copy `packages/i18n/src/en.json:1928`. With no Clipboard
  API, the `?.` chain short-circuits, so neither `.then` nor `.catch`
  runs and the user gets no feedback at all.
- **Reproduction:** On `#/workspace/contact-support` click copy with an
  empty message: "Copied…" appears. Validator FAIL:
  `FamilyWidgets.tsx:206`.
- **Cause:** Global DOM query instead of the controlled message/scoped ref;
  no validation, permission-denial or manual fallback path.
- **Fix required (spec §F09):** Read the intended controlled message;
  validate (incl. whitespace-only); handle missing Clipboard API,
  permission denial, empty content, edits during async copy and retry;
  manual selection fallback; clear stale success on edit; never present
  clipboard success as support submission.
- **Before proof:** Code refs; validator FAIL above.
- **After proof:** PENDING — earlier unrelated textarea, whitespace-only,
  success, rejected clipboard, unavailable clipboard, edited content.

## F10. Replace generic required-field rules — IN_PROGRESS

- **Severity:** Medium. Optional fields block valid submissions and one
  generic message gives no field-level guidance.
- **Current refs:** `SurfaceShell.tsx:45-47` (`missingRequired`: only when
  `kind === "form"`, every field except `search` must be non-empty),
  `:83-87` (submit gate), `:140-144` (single `role="alert"` message, not
  grouped with fields, no `aria-describedby`, no focus move), copy
  `packages/i18n/src/en.json:1907` ("This field is needed."). Non-`form`
  kinds get no required validation at all.
- **Reproduction:** On a `form` surface leave a genuinely optional field
  blank and Apply: blocked with the generic message. Validator FAIL:
  `SurfaceShell.tsx:47`.
- **Cause:** Shared all-fields rule instead of per-task validation schema.
- **Fix required (spec §F10):** Per-task required/optional/conditional/
  cross-field/server-reported rules; date/email/numeric-relationship/
  selection/length validation per approved specs; errors grouped with
  fields, accessible descriptions, focus to first invalid field; reject
  unsupported values without losing other edits.
- **Before proof:** Code refs; validator FAIL above.
- **After proof:** PENDING — valid submission with optional blanks, invalid
  combinations, conditional requirements, error recovery in English and
  Urdu.

## F11. Distinguish blocked operations from empty results — IN_PROGRESS

- **Severity:** High. Every WORK surface simultaneously claims "service not
  connected" and "no records were returned", which are different facts.
- **Current refs:** `SurfaceShell.tsx:66-69` (unavailable panel on every
  surface), `:206-230` (results table whose only body row is the empty
  state), `:170-181` (permanent disabled primary + gated note); copy
  `packages/i18n/src/en.json:1894-1898` ("This service is not connected
  yet" / "Nothing to show yet" / "No records were returned for these
  choices…"). `FamilyWidgets.tsx:82,181` reuse `emptyBody` for
  calendar/canvas placeholders.
- **Reproduction:** Open any WORK route: unavailable panel, empty-results
  table and disabled primary all render together, before any query could
  have run. Validator FAILs: `SurfaceShell.tsx:66,67,173,222`.
- **Cause:** One static presentation for blocked, empty and not-yet-run
  states; no idle/loading/ready/empty/partial/stale/unavailable/denied/
  timed-out/error branches.
- **Fix required (spec §F11):** Explicit state branches; unavailable never
  labelled zero results; reuse existing services where they cover part of a
  task; supported sections stay operational when another fails; reason +
  useful alternative for blocked actions; no permanent disabled controls or
  repeated not-connected panels; typed capability boundary.
- **Before proof:** Code refs and copy; validator FAILs above.
- **After proof:** PENDING — each branch exercised through the relevant
  task; real data takes precedence over fallback presentation.

## F12. Complete visual and behavioral verification — IN_PROGRESS

- **Severity:** Medium. Existing visual evidence cannot prove the
  authorized layouts, and several required checks were never run.
- **Current refs:** `docs/fe03/FE03_QA.md:6` (210 screenshots captured
  unauthenticated, so gated surfaces show sign-in/denied states; only two
  spot-inspected), `:7` (Firefox/WebKit, real device, screen reader and
  live backend journey not run; Urdu native review pending). The claimed
  `docs/fe03/screenshots/` directory is **not in this worktree** at baseline
  (`git ls-files docs/fe03` lists no screenshots; directory absent), so the
  FE-03 captures are not reproducible from `e7b4494`.
  `workspace.test.tsx:42-60` is the only per-surface automated check and it
  asserts placeholder presence (F04).
- **Reproduction:** `ls docs/fe03/screenshots` → absent; read
  `FE03_QA.md:6-7`.
- **Cause:** FE-03 evidence was local/unauthenticated and not retained in
  the repo; FE-04 requires paired desktop/phone evidence for all 195 items
  (390 captures) plus variants.
- **Fix required (spec §F12):** Review every surface at normal readable
  size; desktop + phone, light + dark, English + Urdu, keyboard, RTL,
  truncation, numeric alignment, long content, dialogs, scroll recovery,
  native parity where supported; capture each state with ID + meaningful
  filename; distinguish live / isolated-component / denied / unavailable
  evidence; never present a denied capture as the authorized interface.
- **Before proof:** `FE03_QA.md:6-7`; absent screenshots directory.
- **After proof:** PENDING — indexed captures under a non-deployable
  artifact directory, defects fixed and recaptured, or equivalent safe
  manual inspection recorded per item in `FE04_COVERAGE.json`.

## Cross-cutting observation (not F01–F12)

- **FUT-10 route mismatch:** Appendix A route hint is
  `#/workspace/api-keys`, but the registered slug is
  `developer-credentials` (`surfaces.ts:1007-1008`, access `admin`), with
  matching i18n keys (`packages/i18n/src/en.json:2478`). Recorded as
  `route_note` on FUT-10 in `FE04_COVERAGE.json`; the validator WARNs.
  Decide the intended deep link (and any redirect) before claiming either;
  do not silently rename. Status: IN_PROGRESS.

## Final status

F01-F11 FIXED with task-based regression tests (workspace.test.tsx 33 tests). F12 PARTIAL: 252 captures desktop+phone, spot inspection, tagline fix; Firefox/WebKit/screen-reader/real-device not run, recorded unverified.

## Verification-closure addendum 2026-12-25

F01-F11 re-verified with 390 per-ID cases; new defects fixed: aria-pressed defaults, calendar locale, empty-column review, invalid URL restore, beforeunload returnValue + stale guard expiry, rollover dates, Sources health vs status, copy-token race, swallowed non-ApiError failures, Market cross-market card, export duplicate-download + filename sanitization, sessions honesty note, admin self-disable guard + search, DEV-20/screener copy honesty, FAQ/glossary/directory search-sort, onboarding resume. F12 PARTIAL: Chromium 780/4680, devices/SR/Urdu-native/live pending.
