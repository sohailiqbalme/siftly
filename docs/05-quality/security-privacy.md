---
id: DOC-SECURITY-PRIVACY
title: Security and Privacy
version: 0.3
status: draft
owner: TODO(team)
last_updated: 2026-12-09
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
