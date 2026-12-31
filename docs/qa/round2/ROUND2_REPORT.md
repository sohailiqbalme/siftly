# Round 2 PARTIALs — Phase 03 / 06 / 10 / 11 (2027-01-01)

Branch `cont-h`, base `e9f779d`, local commit only. Ledger
(`docs/master-implementation-ledger.md`) not edited. No secret-shaped
fixtures; synthetic data only. Blocked is not pass; partial is not done.
Same-agent limitation: the implementer also ran the QA, so independence
rows (P11-001) stay PARTIAL.

## What landed

### Phase 03 — evidence usability

- Live browser link-click (Chromium, local fixture server, zero external):
  `frontend/e2e/round2.spec.ts` serves a synthetic filing from
  127.0.0.1, routes `https://www.sec.gov/**` to it, clicks the source
  link in the evidence drawer, and verifies the popup heading and
  `#revenue` anchor; any other external host fails the test.
- PDF annotation / workbook hyperlink tests
  (`backend/tests/security/test_round2_drills.py`): PDF carries URI link
  annotations bound into the structure tree (OBJR + StructParent);
  XLSX carries external hyperlink relationships
  (`TargetMode="External"`), internal sheet links, and no formulas.
- Source-panel screen-reader announcements: `EvidenceDrawer` has a
  visually-hidden polite live region (`role="status"`, `aria-live`,
  `aria-atomic`) announcing loading, then "Evidence for …: … from …"
  (EN + UR i18n key `evidence.announcement`); unit + e2e assertions.
  Real screen-reader evidence stays BLOCKED (P11-030).
- Internal labels removed from human downloads: PDF/XLSX/CSV no longer
  contain report/snapshot/company/metric/rule/section ids, formula or
  threshold versions, `selection_mode`, peer company ids, or
  MET-/RULE-/FR-/AUD-/RM- codes (scrubbed at the write boundary);
  notices are plain sentences; export filename is `company-report.*`.
  Tickers and filing accessions kept. The login-required JSON bundle
  remains the secured technical record (P03-045).

### Phase 06 — reports

- Tagged PDF with stdlib only: StructTreeRoot, Document > H1/H2/P/Link,
  marked content with MCIDs, ParentTree, link annots via OBJR,
  `/MarkInfo <</Marked true>>`, `/Lang`, DisplayDocTitle, bookmarks,
  footer as Artifact. Verified: `pdfinfo` reports "Tagged: yes".
- Urdu PDF: when a free system Nastaliq font is present
  (`SIFTLY_URDU_FONT_PATH` or known system paths; here
  NotoNastaliqUrdu, SIL OFL 1.1), headings are shaped with system
  HarfBuzz (RTL, Arab script) and embedded as Type0/CIDFontType2
  Identity-H with FontFile2 + ToUnicode; visually verified readable.
  No font is vendored and no Python dependency was added.
  Deployment gap: the production backend image (`python:3.12-slim`)
  has neither the font nor HarfBuzz, so deployed Urdu PDFs use the
  honest in-document fallback note until the image adds them; the
  Dockerfile was deliberately not changed unverified (no Docker here).

### Phase 10 — security

- SSRF guard wired into every outbound client. `validate_outbound_url`
  rejects whitespace/control/backslash, %-encoded and trailing-dot
  hosts, credentials, fragments, non-443 ports, private/loopback/
  link-local/reserved IPs, and localhost/.local/.internal; plain http
  only for an explicitly allowlisted loopback (local model). Each
  provider pins its hosts in code (BEA, BLS, Massive, Twelve Data,
  Treasury, SEC, Gemini, Groq, speech); base URLs are validated at
  construction; off-pin config fails closed to an unavailable adapter;
  redirects are never followed and 3xx Locations are re-validated.
  Scope note: hosts are pinned by name in code; DNS-rebinding defence
  beyond name pinning (resolve-and-pin) is not implemented.
- Ownership/isolation/session/history/export drills against the real
  app (Alembic SQLite): anonymous 401 on history, history export, all
  four report exports and saved reports; owner-scoped history and API
  keys (cross-user entry 404, cross-user key list/revoke denied);
  logout revokes the session (cookie replay 401).
- New endpoint `GET /api/v1/assistant/history/export.json`
  (login-required, minimised fields, pages through all own entries;
  OpenAPI + generated types + QA inventory regenerated, drift-stable).
- XSS/file/rate/cache/outage/model drills: script-tag question stored
  and exported as JSON data with nosniff + `default-src 'none'` CSP;
  upload guard now also checks PDF/PNG/JPEG/ZIP trailers (truncated
  `%PDF-` previously accepted); transcribe rejects non-audio and bad
  base64 with 422; ask rate limiter exhausts to `rate_limited`; macro
  cache isolates a provider outage with negative/positive TTLs; model
  503 surfaces as a provider error, never a fabricated answer.

### Phase 11 — QA

- Property tests (seeded, no new dependency): 300 off-pin scheme/host
  combinations never accepted; CSV cells never formula-shaped.
- Accessibility: axe-core in the browser over landing + drawer — no
  critical/serious violations after fixing a real finding
  (`.trace-table-wrap` is now a focusable labelled region). Narrow
  360px / wide 1440px have no horizontal overflow; keyboard Enter
  opens the drawer, the source link is focusable, Escape restores
  focus; light/dark themes; EN→UR sets `dir=rtl` and back; candidates
  500 shows the error state and Retry recovers.
- Evaluation denominators/subgroups reconcile: 1,348 questions,
  unique ids and texts; subgroup sums match the total for split
  (dev 1,054 / held-out 294), language (EN 674 / UR 674), intent,
  category, expected class and ticker, plus language×split and
  language×intent cross-tabs; recorded per-language/per-intent counts
  match the file; `human_ratings == "none"` asserted. This is template
  sanity only, not accuracy; accuracy-over-80 remains "not measured".

## Gate verdicts (this tree, local)

| Gate                                           | Result                                                                              |
| ---------------------------------------------- | ----------------------------------------------------------------------------------- |
| Backend pytest (sharded)                       | 1,877 passed, 6 skipped                                                             |
| Frontend vitest                                | 836 tests; 835 passed + 1 query fixed, fixed files rerun 9/9                        |
| Mobile vitest                                  | 116 passed                                                                          |
| Playwright Chromium (13 smoke + 4 round2)      | 17 passed                                                                           |
| Frontend production build                      | passed (chunk-size warnings only)                                                   |
| ruff format + check                            | clean                                                                               |
| mypy (app + typed test dirs, 437 files)        | clean                                                                               |
| import-linter                                  | 3 kept, 0 broken                                                                    |
| methodology catalogue check                    | passed (26 formulas, 8 rules)                                                       |
| frontend + mobile typecheck, frontend eslint   | clean                                                                               |
| OpenAPI / generated types / QA inventory drift | stable after regeneration                                                           |
| pip-audit                                      | no known vulnerabilities                                                            |
| npm audit                                      | BLOCKED locally: registry audit endpoint 403 policy_denied (not a pass; CI runs it) |
| Secret scan of diff                            | no key-shaped literals (gitleaks is CI-only here)                                   |

## Still BLOCKED (specific, unchanged)

- Native Android/iOS, emulator and physical-device evidence
  (P03-031/035/039, P11-036–038).
- Firefox and WebKit browser evidence (P11-025/026) — Chromium only.
- Real screen-reader evidence (P03-032 reader part, P11-030);
  announcements are implemented and DOM-tested only.
- PSX licence/undertaking answer awaited; both-markets and Postgres
  execution evidence (P11-022). PSX data remains unlicensed; no
  scraping.
- Price-provider-dependent rows: primary price provider still TBD,
  not picked here.
- ≥95% relevance gate (P11-042): no human ratings exist; none
  fabricated.
- Citation/book-page traceability (P11-003/044): no accessible copies;
  nothing invented.
- Urdu PDF in the deployed image (font/HarfBuzz absent from
  `python:3.12-slim`) until the image is updated and verified.
