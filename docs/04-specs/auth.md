---
id: DOC-AUTH
title: Login and Accounts (FR-19, M11)
version: 0.2
status: draft
owner: team
last_updated: 2026-12-06
---

# Login and Accounts (FR-19, M11)

## Status
Implemented in M11 (`backend/app/modules/m11_accounts/`). Decisions D0–D4 and provisional
numbers still require supervisor confirmation (`TODO(supervisor)`).

## Requirements (FR-19.1 to FR-19.11, from the SRS Word file)
- Registration with name, email (unique) and password. Invalid fields or duplicate emails are rejected with standard bilingual `ErrorResponse`.
- Login with email and password. Issues a random server-side session token in an `HttpOnly` cookie (`SameSite=Lax`, `Secure` in production via `AUTH_COOKIE_SECURE`). Rotates session on login. Wrong credentials/unknown email/disabled/locked accounts return an identical `invalid_credentials` error.
- Logout invalidates the session token server-side (`user_sessions.revoked_at`) and clears the cookie.
- Password change requires the old password first and revokes other active sessions.
- Password reset issues a single-use expiring token via `EmailSender` adapter; `reset-request` returns an identical 200 response whether the email exists or not.
- Profile: `GET / PATCH /api/v1/auth/me` views/updates only own `name`, `bio`, `language_preference` (`en` | `ur`). Email change is out of scope (`TODO(supervisor)`).
- Delete account (`DELETE /api/v1/auth/me` with `confirm=true`) removes the `users` row and sessions while retaining `login_audit` rows (with `user_id` only; D4 `TODO(supervisor)`).
- Exactly two roles: `User` and `Admin`. Admin may only `GET /api/v1/auth/users` and `POST /api/v1/auth/users/{id}/disable` (sets `is_active=False`, revokes sessions). First Admin is created via `uv run python -m app.modules.m11_accounts.create_admin` (D2; no auto-seed).
- Login gate (`require_current_user`) and Admin gate (`require_admin_user`) live in `m11_accounts/api.py`.
- Email verification (`POST /api/v1/auth/verify-email`): single-use expiring token flips `email_verified=True`. Login before verification is allowed by default (`AUTH_REQUIRE_VERIFIED_EMAIL=false`, D4 `TODO(supervisor)`).
- API keys (FR-22.4, issue D59): a logged-in user issues (`POST /api/v1/auth/api-keys`, plaintext shown once, SHA-256 hash only stored), lists (metadata only), and revokes (`DELETE /api/v1/auth/api-keys/{key_id}`, own keys only — another user's key is `404`) keys. Header authentication (`X-API-Key` or `Authorization: Bearer`, never a URL) goes through `require_api_key_user` in `m11_accounts/api.py`; `GET /api/v1/auth/api-keys/verify` returns the owner. Revoked/unknown/disabled-account keys return `401` `invalid_api_key`. Account deletion removes keys; Admin disable revokes them. Detail: `docs/03-design/api.md`.

## Pinned Decisions & Schema Notes
- **D0 Password hashing (ADR-0015):** Pinned **Argon2id** (`argon2-cffi`).
- **D1 Endpoints:** `/api/v1/auth/{register,login,logout,password/change,password/reset-request,password/reset-confirm,verify-email,me,users,users/{id}/disable,api-keys,api-keys/verify,api-keys/{key_id}}`.
- **D3 `is_active` column:** Added `is_active: bool = True` to `users` to support Admin disabling (`FLAG` for SRS table update).
- **Email delivery:** Uses injectable `EmailSender` port; when no mail provider is configured, `DevEmailSender` skips external send without inventing a provider and never logs raw tokens.
- **Token storage:** `HttpOnly` cookie only (`SameSite=Lax`, `Secure` flag via `AUTH_COOKIE_SECURE`), never `localStorage`, never URL query strings.

## Provisional numbers (`TODO(supervisor)`)
Stored in `config/rate_limits.yaml` and `app/core/config.py`:
- Session token expiry: `60` minutes
- Password-reset link expiry: `30` minutes
- Email-verification link expiry: `30` minutes
- Account lockout: `5` failed logins → `15` minutes
- Rate limits: login `10` / `15` min per IP + email; reset request `5` / `60` min per email
- Password policy: minimum `8` characters
