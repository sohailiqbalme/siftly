---
id: DOC-AUTH
title: Login and Accounts (FR-19, M11)
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Login and Accounts (FR-19, M11)

## Status
Draft. FR-19 wording and open numbers still need supervisor confirmation.

## Requirements (FR-19.1 to FR-19.11, from the SRS Word file)
- Registration with name, email (unique) and password. Invalid fields are rejected.
- Login with email and password. On success the system issues a token. Wrong credentials
  are rejected with a clear error.
- Logout. After logout the token no longer works.
- Password change. The old password must be correct first.
- Password reset through a link sent to the registered email. The link expires after a
  short, fixed time (TBD).
- Profile: view and update own profile (name, email, bio, language preference). A user
  never sees or changes another user's profile.
- Delete account, after asking once to confirm. Saved work is removed or anonymised,
  as the supervisor decides (TBD).
- Exactly two roles: User and Admin. Only an Admin may view the user list and disable
  a user account. No other admin power exists. No third role.
- Login gate: login is required for deep analysis and saved work (viewing a saved
  analysis, saving an analysis, assistant history). The public cover page (FR-20)
  needs no login.
- Security: passwords stored as hashes with a modern hashing library (Argon2 or bcrypt;
  the team will pin one), never as plain text. Tokens expire after a fixed time (TBD)
  and are sent only over HTTPS, never in a web address. Login attempts are rate-limited.
  Accounts lock for a fixed time after repeated failed logins. Login events are written
  to an audit log. No personal user data is sent to the LLM.
- Email verification: a verification email is sent on registration. Required before the
  first login, or optional, is TBD with the supervisor.

## Token storage (do NOT copy the senior thesis)
The senior thesis stored the JWT in browser localStorage, which any injected script can
read. Our design must choose httpOnly cookies or another safe method and record the
choice with a reason. `TODO(team): choose token storage, with a reason.`

## Modularity
M11 fails safely on its own. If login is down, the public cover page and any already-public
information must still open. A login failure must never break the analysis engines.

## Open numbers (TBD, supervisor)
Token expiry time, lockout attempt count and time, rate-limit numbers, email verification
required or optional, delete remove or anonymise, who creates the first Admin account,
hashing library pin.
