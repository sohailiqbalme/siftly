# Plan: Accounts and login (M11, FR-19)

## Approach
Implement M11 as a strict vertical slice inside `backend/app/modules/m11_accounts/` with
SQLAlchemy 2 ORM models, an Alembic migration, pure domain rules (one file per job),
a repository layer, FastAPI `/api/v1/auth/` routes, a reusable login/admin gate in `api.py`,
a one-time `create_admin` CLI, and React + TypeScript bilingual RTL web screens under
`frontend/src/features/auth/`.

## Files and modules touched
- `config/rate_limits.yaml` + `backend/app/core/config.py`: provisional auth/lockout/cookie settings.
- `backend/app/contracts/auth.py`: finalized `User`, `SessionToken`, `AuditLogEvent` contracts.
- `backend/alembic/env.py` + `backend/alembic/versions/0001_m11_accounts.py`: `users`, `user_sessions`, `one_time_tokens`, `login_audit`.
- `backend/app/modules/m11_accounts/`:
  - `api.py` (public door: `require_current_user`, `require_admin_user`, `get_optional_user`)
  - `router.py` (11 `/api/v1/auth/*` endpoints)
  - `schemas.py` (request/response models)
  - `models.py` (ORM tables)
  - `repository.py` (ORM persistence)
  - `domain/password_hasher.py`, `domain/token_service.py`, `domain/auth_service.py`, `domain/rate_limiter.py`
  - `adapters/email_sender.py` (configurable sender protocol + dev/test adapter)
  - `create_admin.py` (operator CLI for first Admin)
- `backend/app/main.py`: mount M11 `router` on `api_v1_router`.
- `frontend/src/features/auth/` + `packages/i18n/`: bilingual EN/UR RTL auth screens & tests.
- `backend/tests/{unit,integration,invariants,security}/`: unit, end-to-end integration, un-skipped M11 invariant, and ≥20 NFR-10 security tests.
- `docs/04-specs/auth.md`, `docs/03-design/database.md`, `docs/03-design/api.md`, `docs/01-requirements/rtm.md`, `STATUS.md`, `CHANGELOG.md`.

## Data and contracts
- `users`: `id`, `name`, `email` (UNIQUE), `password_hash`, `role` (`User` | `Admin`), `bio`, `language_preference` (`en` | `ur`), `email_verified`, `is_active`, `failed_login_count`, `locked_until`, `created_at`.
- `login_audit`: `id`, `user_id`, `event`, `time`, `result`.
- `user_sessions`: `id`, `token_hash` (SHA-256), `user_id`, `expires_at`, `revoked_at`, `created_at`.
- `one_time_tokens`: `id`, `token_hash` (SHA-256), `user_id`, `purpose`, `expires_at`, `used_at`, `created_at`.

## Errors and edge cases
- Every failure returns bilingual `ErrorResponse` (`error`, `message`, `message_ur`, `request_id`).
- Generic `invalid_credentials` message for wrong password, unknown email, disabled account, and locked account (no enumeration).
- Identical response on `password/reset-request` for known and unknown emails.
- No raw passwords, session tokens, or reset/verify tokens ever stored or logged.

## Test strategy
- **Unit:** Argon2id hashing, token hashing/expiry, password policy, lockout timing, rate limiting.
- **Integration:** Full lifecycle (`register -> verify -> login -> me -> patch -> change password -> logout -> reset -> delete`, `admin list + disable`, `non-admin 403`, protected-route login gate).
- **Invariant:** Un-skip `test_saved_analysis_without_login_is_rejected` in `backend/tests/invariants/test_invariants.py`.
- **Security (NFR-10):** ≥20 cases covering brute force, lockout, rate limit, expired/revoked/reused tokens, cookie flags, SQLi/XSS payloads, privilege escalation, cross-user isolation, and no raw secrets in logs.
- **Frontend:** Vitest + Testing Library covering register, login, profile, password change, reset, verify, EN + UR RTL switching, and zero AI icons.

## Risks
- Provisional numbers require supervisor confirmation (`TODO(supervisor)` markers).
- `is_active` addition on `users` needs SRS table sync by the team.
- Local PostgreSQL vs SQLite in CI/unit tests: keep ORM queries standard SQLAlchemy 2 compatible with both PostgreSQL 18 and SQLite.
