# 16 — Frontend, Mobile & Backend Compatibility

## Parity & Access-Gating Comparison
| Capability | Web (`frontend/`, 28 views) | Mobile (`mobile/`, 20 views) | Gap |
|---|---|---|---|
| **Market (macro)** | Public | **Gated** | Policy mismatch (`AUD-038`) |
| **Peers** | Public (watchlist, number lines) | **Gated** (simpler, requires company) | Policy mismatch (`AUD-038`) |
| **Settings** | **Gated** | Public | Policy mismatch (`AUD-038`) |
| **Company Analysis / Report** | Full ingest+build (`ensureBackendReport`), price labels, OBS-001, Recharts trends, 7 tabs, export JSON/CSV | Read-only 5 parallel GETs; **no ingest/build on 404, no OBS-001, no export** | Major parity gap |
| **Search** | 300ms debounce, AbortController, sector pills, verified-only, 429 countdown, degraded notice | Manual submit only, no debounce/AbortController/filters/429 countdown, **has degraded notice** | Major parity gap |
| **Assistant & Voice** | Chat + Web Speech + MediaRecorder/transcribe + TTS | Single Q&A + history + **no native recording/playback** (`transcribeVoice` unused) | FR-15 / FR-16 gap (`AUD-018`) |
| **Auth** | Full (login/register/verify/reset/profile/pw/delete/admin) | **Login, logout, session check only** | Major parity gap |
| **Saved** | "Not available" (no backend) | "Not available" (no backend) | Shared gap (`D67` / `FR-28`) |
| **Companies browse** | Yes | Missing | Parity gap |
| **Native build** | Vite prod build passes | **No `android/` or `ios/` folders** | Blocker (`AUD-018`) |

## Shared Packages & i18n
- **`@siftly/i18n`:** **1,538 EN keys / 1,538 UR keys** — 0 missing, 0 empty, 0 list mismatches.
- **`@siftly/api-types`:** `generated.ts` clean (`make drift` exit 0); web `client.ts` still hand-types 5 responses instead of importing `generated.ts`.
- **`@siftly/shared`:** shared `macroPayload`, `searchNotice`, `sourceStatus`, `formatDate`, `initI18n`.
- **Not shared (duplicated, `AUD-050`):** `tokens.ts` (mobile lacks `dangerBg`/`dangerText`), `requestJson`/`ApiError`, `authClient.ts`, and `formatFigure.ts` (554L) vs web formatters.

## Client Defects Summary
- **`AUD-020` (P1):** `frontend/src/api/client.ts:401` hardcodes `market_code: "US"`.
- **`AUD-018` (P1):** `mobile/src/api/config.ts:12` hardcodes `http://127.0.0.1:8000` (fails on Android emulator/devices); no `SecureStore`/`Keychain`/cookie-jar or 401 redirect; `AbortSignal.timeout(30_000)` unverified on RN Hermes; `mobile/src/features/shell/TickerTape.tsx:50` takes `found[0]` without exact ticker match.
- **`AUD-038` (P2):** `downloadEvidenceBundle()` (`client.ts:1301-1325`) bypasses `requestJson` (no timeout/Retry-After/status on non-JSON error); `check-no-sample.mjs` skips `mobile/src/` and `packages/shared/src/`.
- **`AUD-039` (P2):** `i18n.getResourceBundle(i18n.language)` without `normalizeLanguage()`; hardcoded source strings in `TickerTape`/`client.ts` and raw English `valued.name` on mobile Urdu; `recognition.start()` unguarded; `new Blob()` drops `mimeType`; `AuthSplitScreen` `sessionStorage` unguarded.
- **`AUD-050` (P3):** Monolithic `client.ts` (1,506L) / `formatFigure.ts` (554L), `StyleSheet.create` in render (`mobile/App.tsx:207`), mobile calls unversioned `/health`, `PREFERRED_TICKERS` hardcoded, `run.sh` hardcoded probe ports.
- **No AI icons / No XSS / No auth in localStorage:** Verified clean across both `frontend/src` and `mobile/src`.

## Infrastructure Compatibility (`docker-compose.yml`, `nginx-frontend.conf`, `run.sh`)
- `AUD-001` (P0): `staging-db` mounts `/var/lib/postgresql/data` with `postgres:18`.
- `AUD-019` (P1): `docker compose config` fails without `STAGING_POSTGRES_PASSWORD`.
- `AUD-017` (P1): `nginx-frontend.conf` omits `client_max_body_size` (1 MB default vs 5 MB / ~6.7 MB base64 voice uploads).
- `AUD-037` (P2): dev ports `8000/5173/8080` bound to `0.0.0.0` instead of `127.0.0.1:`.
