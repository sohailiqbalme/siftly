# Spec: Accounts and login (M11, FR-19)
Objective: O8   Module: M11   Status: proposed (awaiting D0–D4 & supervisor confirmation)

## Purpose
Provide production-ready user accounts, authentication, server-side session management,
profile management, role-based access control, and security audit logging (FR-19.1 to
FR-19.11), protecting saved analyses and assistant history.

## Scope

### In scope
- **FR-19.1 Registration:** Create account with `name`, unique `email`, and `password`; send single-use verification link.
- **FR-19.2 Login:** Authenticate with `email` and `password`; issue random server-side session token in an `HttpOnly` cookie; record audit event; enforce lockout & rate limits.
- **FR-19.3 Logout:** Invalidate session token server-side and clear cookie.
- **FR-19.4 Password change:** Require correct old password before setting new password; invalidate other active sessions.
- **FR-19.5 Password reset:** Request reset link (identical response whether email exists or not); confirm with single-use expiring token.
- **FR-19.6 Profile:** View and update own `name`, `bio`, `language_preference` (`en` | `ur`).
- **FR-19.7 Delete account:** Require explicit confirmation; remove user row while retaining `login_audit` rows (with only `user_id`, no personal data).
- **FR-19.8 Roles:** Exactly two roles (`User`, `Admin`). Admin may ONLY list users and disable a user account (`is_active = False`). No third role, no other admin power.
- **FR-19.9 Login gate:** Reusable FastAPI dependency rejecting unauthenticated requests with 401 standard bilingual `ErrorResponse`.
- **FR-19.10 Security:** Argon2id hashing (D0 / ADR-0015), rate limits, account lockout, `HttpOnly` `SameSite=Lax` cookies (`Secure` flag via config), `login_audit` table, no secrets/tokens in URLs or logs, no `localStorage`, no LLM calls.
- **FR-19.11 Email verification:** Single-use expiring verification token; `email_verified` changes only via verification confirmation.
- **Web screens (M9 auth slice):** Register, Login, Logout, Profile, Change Password, Password Reset Request + Confirm, Email Verification notice/confirm — English + Urdu, RTL on Urdu, no AI icons.

### Out of scope
- BYOK key storage (deferred per ADR-0009).
- Two-factor authentication (2FA — FR-23.8).
- Public cover page (FR-20 — built later).
- Mobile auth screens (Step 11 — uses the same `/api/v1/auth/` API).
- Email address change after registration (`TODO(supervisor)` — requires re-verification flow).
- Payment/billing or any LLM/price-provider integration.

## Provisional numbers (`TODO(supervisor)`)
All numbers below are provisional defaults stored in `config/rate_limits.yaml` and `Settings`:
- Session token expiry: **60 minutes** (`TODO(supervisor)`).
- Password-reset link expiry: **30 minutes** (`TODO(supervisor)`).
- Email-verification link expiry: **30 minutes** (`TODO(supervisor)`).
- Account lockout: **5 failed logins → 15 minutes** (`TODO(supervisor)`).
- Rate limits: **login 10 requests / 15 min per IP + email**; **reset request 5 requests / hour per email** (`TODO(supervisor)`).
- Password policy: **minimum 8 characters** (no extra complexity rule invented; `TODO(supervisor)`).

## Decisions recorded for confirmation (D0–D4)
- **D0 (Hashing):** Argon2id (`argon2-cffi`) per ADR-0015.
- **D1 (Endpoints):** `/api/v1/auth/{register,login,logout,password/change,password/reset-request,password/reset-confirm,verify-email,me,users,users/{id}/disable}`.
- **D2 (First Admin):** No automatic admin seed; create via one-time CLI `uv run python -m app.modules.m11_accounts.create_admin`.
- **D3 (`is_active` field):** Add `is_active: bool = True` on `users` for account disabling (flag for SRS Table update).
- **D4 (Email verification & delete mode):** Login allowed before verification (verification link still sent; `TODO(supervisor)`), and account deletion removes the `users` row while retaining `login_audit` (`TODO(supervisor)`).

## Acceptance criteria (GIVEN / WHEN / THEN)

- **FR-19.1 Registration:**
  - GIVEN valid `name`, unique `email`, and password (≥ 8 chars) WHEN `POST /api/v1/auth/register` THEN return 201 with `User` (`role="User"`, `email_verified=False`, `is_active=True`), store Argon2id hash, create single-use verification token, and write `register` audit event.
  - GIVEN an already-registered `email` WHEN `POST /api/v1/auth/register` THEN return 409 standard bilingual `ErrorResponse` (`email_exists`).
- **FR-19.2 Login:**
  - GIVEN active user with valid credentials WHEN `POST /api/v1/auth/login` THEN rotate/create server-side session, set `HttpOnly` cookie, reset failed count, and write `login` (`success`) audit event.
  - GIVEN wrong password, unknown email, or disabled account WHEN `POST /api/v1/auth/login` THEN return 401 with identical generic bilingual `ErrorResponse` (`invalid_credentials`), increment failed count (if user exists), lock after 5 failures for 15 minutes, and write `login_failed` audit event.
- **FR-19.3 Logout:**
  - GIVEN an authenticated session WHEN `POST /api/v1/auth/logout` THEN revoke session server-side, clear cookie, write `logout` audit event, and reject subsequent requests using that cookie with 401.
- **FR-19.4 Password change:**
  - GIVEN authenticated user with correct `old_password` and valid `new_password` WHEN `POST /api/v1/auth/password/change` THEN update Argon2id hash, revoke other sessions, and write `password_change` audit event.
  - GIVEN wrong `old_password` WHEN `POST /api/v1/auth/password/change` THEN reject with 400 standard `ErrorResponse` and leave password unchanged.
- **FR-19.5 Password reset:**
  - GIVEN any `email` (registered or unknown) WHEN `POST /api/v1/auth/password/reset-request` THEN return identical 200 acknowledgement without leaking account existence.
  - GIVEN valid unexpired unused reset token and valid new password WHEN `POST /api/v1/auth/password/reset-confirm` THEN update password, mark token used, revoke active sessions, and write `password_reset_confirm` audit event.
  - GIVEN expired, invalid, or already-used reset token WHEN `POST /api/v1/auth/password/reset-confirm` THEN reject with 400 standard `ErrorResponse`.
- **FR-19.6 Profile:**
  - GIVEN authenticated user WHEN `GET /api/v1/auth/me` or `PATCH /api/v1/auth/me` THEN view/update only own `name`, `bio`, `language_preference` (`en` | `ur`); ignore/reject `role`, `email`, `email_verified`, `is_active`.
- **FR-19.7 Delete account:**
  - GIVEN authenticated user confirming `confirm=true` WHEN `DELETE /api/v1/auth/me` THEN remove `users` row and sessions, retain `login_audit` rows with `user_id` only, and clear cookie.
  - GIVEN `confirm=false` WHEN `DELETE /api/v1/auth/me` THEN reject with 400 and keep account.
- **FR-19.8 Roles & Admin:**
  - GIVEN `Admin` user WHEN `GET /api/v1/auth/users` or `POST /api/v1/auth/users/{id}/disable` THEN return user list or set `is_active=False` and revoke their sessions.
  - GIVEN `User` (non-admin) WHEN calling `/api/v1/auth/users*` THEN return 403 standard bilingual `ErrorResponse`.
- **FR-19.9 Login gate:**
  - GIVEN unauthenticated or revoked-session request to a gated endpoint WHEN called THEN return 401 standard bilingual `ErrorResponse`.
- **FR-19.11 Email verification:**
  - GIVEN valid unused unexpired verification token WHEN `POST /api/v1/auth/verify-email` THEN set `email_verified=True` and mark token used.
