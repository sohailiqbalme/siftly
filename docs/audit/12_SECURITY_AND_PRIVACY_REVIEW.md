# 12 — Security & Privacy Review

Defensive review of repository code, config, and security tests (no offensive testing; `.env` not read).  
Secret scan (`gitleaks detect --source . --no-banner --redact`): **409 commits scanned, 0 leaks found** (1 known test-password commit allowlisted in `.gitleaks.toml`).

## Controls Confirmed Present
- **Password hashing:** Argon2id (`argon2.PasswordHasher()` defaults), dummy hash on unknown/disabled/locked login and duplicate register.
- **Sessions:** `secrets.token_urlsafe(32)`, SHA-256 hash stored, `HttpOnly=True`, `SameSite=lax`, `Secure` forced `True` when `APP_ENV=production`, rotated on login. No auth tokens in `localStorage`.
- **CSRF:** `is_cross_site_cookie_request()` (`core/security.py:255-282`) rejects foreign `Origin` and `Origin: null` (403) on cookie mutations.
- **XSS / Code injection:** Zero `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `document.write`, `eval(`, `new Function` in web/mobile. Strict nginx CSP without `'unsafe-inline'`. XXE guarded in Treasury XML.
- **Request limits & headers:** Global 1 MiB / voice 8 MiB chunked-safe ASGI body cap; `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store`, CSP, conditional HSTS.
- **API keys:** `sft_<token>`, SHA-256 hashed, `hmac.compare_digest`, header-only (`X-API-Key` or `Bearer`), shown once, revocable, audited.
- **Production config guard:** Refuses `"fake"` placeholder secrets when `APP_ENV=production`.
- **LLM privacy:** No email/user_id/name/PII sent in `build_prompt_text`.

## Confirmed Security Defects & Gaps
| ID | Sev | Area | Evidence / Risk |
|---|---|---|---|
| `AUD-015` | **P1** | Token brute-force throttling | `m11/domain/rate_limiter.py:72`: key `token-confirm:{ip}:{hash_token(token)}` gives each random token guess a fresh 5-attempt bucket and grows dict unboundedly. |
| `AUD-016` | **P1** | Missing backend auth (`D54`) | M1–M7 ingest, validation, analysis, risk, peers, report-build, figure-evidence, and LLM `/explain/*` routes require **no login**. |
| `AUD-033` | **P2** | Auth lifecycle & email | `register_user` returns `409 email_exists` (enumeration); API keys have no expiry/scopes and survive password change/reset; `DevEmailSender` is the only email backend. |
| `AUD-034` | **P2** | CSV formula injection | `m6/domain/export_csv.py:40-44` `_safe_cell` skips leading `"-"` and is not applied to `item.value`. |
| `AUD-035` | **P2** | Limiter memory & clustering | `SlidingWindowRateLimiter` (`core/security.py:157-189`) is in-memory and `_prune_expired_keys` drops expired keys only (active-key flooding unbounded). |
| `AUD-036` | **P2** | Backup integrity | `scripts/db_backup.py:315` warns & allows restore on missing manifest; `_scrub` ignores URL-encoded passwords; no encryption/off-site copy. |
| `AUD-037` | **P2** | Dev port exposure | `docker-compose.yml:59,78,94` bind `8000/5173/8080` to `0.0.0.0` despite localhost-only comment. |
| `AUD-018` | **P1** | Mobile session storage | No `SecureStore`/`Keychain`/cookie-jar dependency in `mobile/package.json`; plain HTTP `127.0.0.1:8000`. |
| `AUD-046` | **P3** | Prompt injection hardening | `prompt_builder.py:239` appends raw user question inline without system-role separation or delimiter. |
| `AUD-047` | **P3** | Audit & headers | `update_own_profile` unaudited; `password_change`/`api_key_*` keyed per-IP; missing `Permissions-Policy` header; no `CORSMiddleware`. |
| `AUD-047` | **P3** | TLS (`D62`) | No hosted HTTPS/TLS termination configured yet (local dev/staging run HTTP). |

Note: `AUTH_DEV_LOG_LINKS=true` logs `to_email` in dev only. `frontend/src/features/auth/AuthSplitScreen.tsx` persists `siftly-check-email` in `sessionStorage` without try/catch (`AUD-039`).
