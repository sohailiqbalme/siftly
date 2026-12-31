---
id: DOC-SECURITY-PRIVACY
title: Security and Privacy
version: 0.4
status: draft
owner: TODO(team)
last_updated: 2026-12-31
---

# Security and Privacy

This is the full detail for FR-23 (Security) in the SRS Word file. The SRS Word file wins
if this file and the SRS disagree.

## Threat model (FR-23.1)
The system writes down who may attack it and what they want, and reviews that list before
each release. Reviewed 2026-12-09 (Step 12, NFR-5): the list below is current against the
code — all five attackers are still the right ones, and no new attacker was found. The
one stale line in the previous version (the token-storage TODO below) is corrected here.
- A stranger who tries to log in as another user (user accounts).
- A stranger who steals or guesses an API key (API access).
- A stranger who reads or changes the database (company data, saved work, user data).
- A user who tries to trick the assistant into ignoring its rules or leaking data
  (prompt injection).
- A broken or changed outside service (SEC EDGAR, price provider, LLM provider).

## Common attacks — OWASP basics (FR-23.2)
- No SQL injection: database queries go only through the ORM or parameterised queries,
  never built from user text.
- No cross-site scripting: no raw HTML is shown to users.
- Safe sessions: tokens are stored in httpOnly cookies or another equally safe method,
  with the choice and the reason recorded. Tokens are never stored in browser localStorage.
- Production uses HTTPS only. Security headers are turned on.

## Prompt injection (FR-23.3)
A user must never be able to trick the assistant into ignoring its rules, leaking data,
or giving advice. The assistant only ever receives verified numbers and the user's
question, never secrets, never raw filings, and never another user's data.

## Secrets and libraries (FR-23.4)
- No secret in code, Git, logs, or the browser. Keys live in server settings only
  (`.env`, see `.env.example` with fake values).
- A key is rotated when a person leaves the team or when a key leaks.
- Dependency scanning runs on every build. A known hole in a library blocks the build
  until it is fixed.

## Privacy (FR-23.5)
- No personal user data is ever sent to the LLM.
- No password, token, API key, or secret is ever logged.

## Audit log (FR-23.6)
Sensitive actions are written to an audit log — login, logout, password change, account
disable, API key create, API key revoke — with who, what, when, and the result.
Login events go to the `login_audit` table (FR-19).

## Rate limiting and lockout (FR-23.7)
Login and the public API are rate-limited, and repeated failed logins lock the account.
The numbers (how many tries, how long the lockout lasts, how many requests per minute)
are provisional and will be confirmed with the supervisor — no number is invented here.

## Security testing (FR-23.8)
The login and security test set in NFR-10 (at least 20 cases, 100% pass before release)
covers the OWASP basics above and the prompt-injection guard. The set is run before
each release.

## Out of scope for now
- Two-factor authentication (2FA) is NOT built now. Login security is covered by FR-19
  and this document. 2FA may be added later.
- No payment, billing, or API marketplace (FR-22.5).

## Safe sessions (FR-23.2, decided)
Token storage is decided (not a TODO any more): server-side sessions, with the raw token
held only in an HttpOnly cookie (`SameSite=lax`; `AUTH_COOKIE_SECURE=true` in production,
false for local HTTP dev). Tested by TC-SEC-03–09. Token expiry, lockout and rate-limit
numbers stay `TODO(supervisor)`.

## Rules (NFR-5, summary)
- Provider and LLM keys stay in server settings only. Never sent to the browser or mobile app.
- All outside traffic uses HTTPS. Each API input is checked against a typed schema.
- No personal user data is sent to the LLM.
- Passwords are stored as hashes with a pinned modern library, never as plain text.
- Tokens expire after a fixed time. Login attempts are rate-limited. Login events are
  written to an audit log.
- No secrets in Git. Only `.env.example` with fake values.
- API keys follow the same rules as passwords and tokens: stored hashed, never in plain
  text, never logged, and can be revoked (FR-22.4).
- `TODO(supervisor)`: token expiry and lockout numbers, rate-limit numbers. (Token storage
  is decided — see "Safe sessions" above.)

## Retrieval, tools and assistant surface (Phase 07-10, reviewed 2026-12-31; round-2 live wiring 2027-01-01)

The assistant now retrieves from repo-owned knowledge collections
(`config/knowledge.yaml`) and plans over typed read-only tools. The
threat list above gains these reviewed surfaces:

- **Retrieval permissions.** Permission filtering runs before scoring:
  public entries for anyone, authenticated entries only for a logged-in
  caller, owner entries only for that owner. A private entry cannot
  influence ranking, counts or snippets for anyone else. Collections
  without a licensed source (company disclosures, published events,
  PSX) are blocked and never indexed; the project licence is not chosen
  yet, so repo-owned entries are internal educational use only.
- **Untrusted documents and user text.** Retrieved text and questions
  are untrusted input. Instruction-like lines are stripped before a
  retrieved claim is quoted, entries carrying private-note, secret or
  developer-instruction patterns are rejected at load, and sentinel
  tests prove document text cannot change permissions, source or tool
  policy. No raw untrusted file or personal record is sent to an
  external model; the model payload is allowlist-minimised to verified
  figures and the question.
- **Typed tools.** The planner may only name allowlisted read-only
  tools with typed inputs; permission is checked on every call, calls
  and time are bounded, failures return partial not-available results,
  and SQL/URL arguments are refused. There is no model-authored SQL
  and no arbitrary network. News and macro values stay not available
  until a licensed source is connected.
- **Ownership and isolation.** History, exports and conversation
  context are owner-scoped server-side; another account reading,
  exporting or deleting them gets nothing. Round 2 persists
  conversation context (migration 0017, context fields only, never
  claim text) and exposes owner-only history deletion, bulk delete,
  retention run and export endpoints; another user's conversation or
  history id returns 404 and bulk deletion of another user's ids
  deletes nothing. Retrieval ranking is lexical + local TF-IDF —
  honestly not semantic embeddings — and repo-authored entries carry
  an internal-use-only licence label in tool results and evidence. Sessions stay httpOnly
  cookies with revocation; history is protected by the login gate and
  per-user rate limits.
- **Rendering, SSRF and files.** Answer text renders as text, never
  raw HTML (XSS); server-side HTML surfaces escape untrusted strings.
  Outbound URLs pass an SSRF guard (https, allowlisted host, no
  credentials, no private/loopback/link-local address). File uploads
  are type-checked by magic bytes with a size cap.
- **Minimisation, redaction, errors.** Logs and errors redact
  secret-shaped values and emails; the standard error shape is
  bilingual (English/Urdu) with a request id and never a stack trace,
  database error or secret. Fallback frequency and reasons are counted
  without question text or user ids.
- **Recovery.** Backup restore and migration rollback are measured by
  local tests (SQLite round-trip; downgrade one migration and
  re-upgrade). Provider outage, stale index (index version bumps on
  refresh/withdraw), cache invalidation and model failure all fail
  closed to the deterministic fallback or not-available, never to a
  guessed figure. No live third-party security testing is performed;
  security tests run locally against synthetic data only.
