# Provider setup — keys Sohail must create himself

Written 2026-12-13 (night run T4). Every key below is free. **Live smoke
is not done for any keyed provider until Sohail adds his own key** — all
keyed adapters are fixture-tested only (D98). Nobody else can do these
signups for him, and no key value must ever be pasted into chat, git,
screenshots, or this repo.

## Rules for every key

1. Put each value only in the repo-root `.env` file (copy `.env.example`
   to `.env` first if it does not exist). Never commit `.env`.
2. Do not enable billing / do not add a payment method for any provider
   below. If a signup flow demands a card for the free tier, stop and
   record that instead of paying.
3. Pakistan signup availability was not stated on the official pages
   checked (2026-12-11 research, re-checked for prices 2026-12-13). If a
   provider blocks the region, record it — do not use VPN circumvention.
4. After adding a key, restart the backend so it re-reads `.env`, then
   run the smoke checklist at the end and record the date and result.
5. Licence warning for prices (T4 terms re-check,
   `docs/04-specs/data-sources.md`): Twelve Data Basic and Massive
   Stocks Basic are personal/internal free licences. Showing derived
   price figures to other people (panel, testers, public demo) is not
   clearly covered — Massive's own guidance calls that Business-plan
   use, and Twelve Data treats public/customer-facing AI output as a
   separate licence class. Keep `PRICE_PROVIDER=none` (the shipped
   default) until the supervisor/B2 decision confirms the demo scope,
   or the provider gives written permission. Enabling a price key for
   Sohail's own internal testing is his call to make knowingly.

## 1. Twelve Data (price option A — only one price provider is needed)

- Env: `TWELVE_DATA_API_KEY=...` and `PRICE_PROVIDER=twelve_data`
  (only when deliberately enabling; see licence warning above).
- Steps: sign up for a free Basic account at twelvedata.com → verify
  email if asked → open the dashboard API-keys page → copy the key →
  paste it into `.env` as `TWELVE_DATA_API_KEY`.
- Free limits checked 2026-12-13: 8 API credits/minute, 800/day.
- Terms: https://twelvedata.com/terms

## 2. Massive, formerly Polygon (price option B — alternative to Twelve Data)

- Env: `MASSIVE_API_KEY=...` and `PRICE_PROVIDER=massive`
  (only when deliberately enabling; see licence warning above).
- Steps: sign up at massive.com (free tier, no credit card) → answer
  the non-professional registration questions truthfully → open the
  dashboard keys page → create/copy a key (name it for this project) →
  paste it into `.env` as `MASSIVE_API_KEY`.
- Free limits checked 2026-12-13: Stocks Basic $0, end-of-day,
  2 years history, 5 API calls/minute.
- Terms: https://massive.com/legal/market-data-terms-of-service

## 3. BEA (macro: real GDP growth, PCE / core PCE)

- Env: `BEA_API_KEY=...` (the 36-character UserID).
- Steps: register at https://apps.bea.gov/API/signup/ with name (or
  organisation name) and a valid, non-disposable email → agree to the
  BEA terms → open the email BEA sends → **click the activation link**
  (the UserID is inactive until clicked) → paste the 36-character
  UserID into `.env` as `BEA_API_KEY`.
- Without this key the BEA indicators show Not available; Treasury and
  BLS macro still work. BEA figures must carry the BEA API notice and
  no implied endorsement (already in the response contract).

## 4. Gemini (LLM primary)

- Env: `GEMINI_API_KEY=...`
- Steps: sign in to Google AI Studio with a Google account → accept
  the terms if prompted → open the API keys page (Get API key) → copy
  the automatically created key, or click Create API key and follow
  the dialog (new or existing project) → paste it into `.env` as
  `GEMINI_API_KEY`. Do **not** set up Cloud Billing — that upgrades to
  the paid tier.
- Record the project's real free limits from inside AI Studio after
  signup (Google no longer publishes exact free limits; see the
  2026-12-11 research brief). Disclosure: the free tier uses submitted
  content to improve Google products, human review possible — this
  system sends only verified public figures and the user question,
  never personal data.

## 5. Groq (LLM backup + Whisper voice transcription)

- Env: `GROQ_API_KEY=...` (one key covers both the backup LLM and
  voice transcription).
- Steps: create an account at console.groq.com (free plan, no payment
  method) → select/create the project the key should belong to (keys
  are project-specific) → open API Keys (console.groq.com/keys) →
  Create API Key, name it for this project → copy it immediately into
  `.env` as `GROQ_API_KEY` (assume it is shown only once).
- Confirm the free limits on the console Limits page after signup and
  record them; do not rely on third-party tables.

## Optional: BLS (macro, higher limit only)

- Env: `BLS_API_KEY=...` — optional. Without it the no-key route is
  used at the lower daily limit already configured. Register at
  data.bls.gov/registrationEngine if the higher limit is ever needed.
  Treasury needs no key. There is no FRED key to create — FRED is not
  used (its terms ban database storage and LLM-connected use).

## No new provider from T4

Alpha Vantage, Finnhub, Stooq, and Alpaca were researched on
2026-12-13 and **not built** (terms forbid or do not clearly allow
storage plus derived/LLM display to other users; details in
`docs/04-specs/data-sources.md`). Do not create keys for them for this
project unless that decision is revisited with written permission.

## Smoke checklist after adding keys (record date + result each time)

Live smoke has **not** been done yet. After Sohail adds a key and
restarts the backend:

1. `GET /api/v1/health` — the configured source flips to live
   (booleans only; no key value is ever shown).
2. Price key (only if deliberately enabled): ingest one company,
   confirm price metrics compute with provider + price-as-of date and
   the raw close is nowhere displayed or returned.
3. BEA key: open Market conditions, confirm GDP/PCE cards show values
   with period, retrieval date, and the BEA notice; verify the BEA
   table ids against the live response before citing figures.
4. Gemini/Groq keys: ask the assistant one English and one Urdu
   question, confirm verified figures, verifier badge, and fallback
   still answers with keys removed; check the NFR-9 log records
   provider/model/tokens with cost 0.
5. Groq voice: record one short English and one Urdu question,
   confirm the transcript is editable before sending.
6. Write the outcome (date, provider, pass/fail, any limit seen) into
   STATUS.md / the thesis notes. Never record the key itself.
