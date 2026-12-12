# M7 LLM adapters — free providers behind one port

The LLM only explains verified figures. Every adapter implements the
`LlmAdapter` protocol in `llm_adapter.py`: it receives an `LlmPrompt`
(verified evidence, verified findings, the user's question — nothing
else) and returns typed statements that the claim verifier checks
before anything is shown. No adapter calculates or invents numbers.

## Providers (free tiers, no budget)

Selection and models live in `config/providers.yaml` (`llm` section);
keys live in `.env` only (`GEMINI_API_KEY`, `GROQ_API_KEY`, `SecretStr`
in settings, read via `.get_secret_value()` in `adapter_factory.py`),
sent in headers, never in URLs or logs. The daily quota and
per-provider concurrency cap also live in config
(`llm.daily_call_quota` / `llm.max_concurrent_calls`, provisional).
Auth posture: explain endpoints are unauthenticated and per-IP rate
limited (`config/rate_limits.yaml`); M8 assistant endpoints require
login.

- **Gemini (primary)** — `gemini_llm_adapter.py`, `generateContent`
  with JSON response mode + the shared statements schema.
- **Groq (backup)** — `groq_llm_adapter.py`, OpenAI-compatible
  `chat/completions` with JSON-object response mode.
- **Local (optional, off by default)** — `local_llm_adapter.py`, the
  same OpenAI-compatible `chat/completions` shape against a server the
  user runs themselves (Ollama, llama.cpp, LM Studio). Selection is
  still here (`llm.primary` / `llm.backup` may name `local` in
  `config/providers.yaml`), but its URL, model, timeouts, and token
  limit live in `config/llm.yaml` (`local` section, parsed by
  `local_llm_config.py`). No key is needed; an optional one lives in
  `.env` as `LOCAL_SERVER_API_KEY` (Bearer header only). Naming
  `local` while `config/llm.yaml` disables it is a config error and
  fails closed. Cost and shadow cost are 0. Setup guide:
  `docs/07-delivery/local-model-setup.md`; check script:
  `scripts/run_local_model_check.sh`.
- **Failover** — `failover_llm_adapter.py`: primary, then backup, on
  429 / 5xx / timeout / network / schema-invalid replies, inside the
  config time budget (Gemini 7s + Groq 4s of a 12s budget), with a
  per-provider circuit breaker (config threshold/cooldown).
- **One provider only** — that provider alone. **None available, or
  all down** — the deterministic fallback template answers. There is no fake draft
  in production; `FakeLlmAdapter` exists for tests only and is used
  only when a caller injects it explicitly.

Both providers share one prompt builder (`prompt_builder.py`) and one
reply parser (`draft_parser.py`): JSON statements only
(`plain|number|evaluative|causal`), numbers copied character for
character from the evidence result strings, answer in the question's
language (English or Urdu), no advice, no prediction.

## Disclosure — read before enabling keys

- **Local provider:** with the default loopback-only config, the
  prompt (verified figures, finding labels, the user's question) never
  leaves the machine: non-loopback URLs — LAN addresses included —
  are rejected at config load and again at adapter construction, and
  redirects/proxy env vars cannot bounce the request elsewhere. The
  only override is `local.allow_non_local: true` in
  `config/llm.yaml`, which additionally requires HTTPS; setting it
  means evidence leaves the machine for that host. Bind your local
  server to `127.0.0.1` as well.

- **Gemini free tier:** Google uses submitted content to improve its
  products and human review is possible. That is why the prompt
  contains only verified public financial figures, finding labels, and
  the user's question — **never personal data** (no names, emails,
  account data, or saved-analysis contents). Exact free limits are not
  published; they are visible in AI Studio for the project.
- **Groq free tier:** Groq states it does not train on submitted
  data; request logs are possible for up to 30 days unless
  zero-retention is enabled on the account. The binding free limit is
  tokens per day, so prompts stay lean and output is capped in config.
- **Logging (NFR-9):** one `llm_call` line per attempt — provider,
  model, input/output tokens, latency, estimated cost 0 (free tiers),
  plus a shadow cost from the versioned price table in
  `config/providers.yaml` showing what the same tokens would cost on
  paid tiers. Keys, prompt text, and personal data are never logged.

## Adopting a paid provider later (exact steps — not config-only)

No redesign, but registration is a code step: (1) write one new
adapter class implementing `LlmAdapter` (reuse `HttpLlmAdapter`,
`prompt_builder.py`, and `draft_parser.py`; settings and key injected,
key only in a header); (2) register the class in `_ADAPTER_CLASSES` in
`adapter_factory.py` — an unregistered provider name in config fails
closed by design; (3) add the key field to `Settings` as `SecretStr`
plus `.env.example`, read via `.get_secret_value()` in the factory;
(4) add its `llm.<provider>` block (model, HTTPS base URL, timeout)
and shadow-or-real price entry to `config/providers.yaml`, and name it
primary/backup in config; (5) fixture tests with `httpx.MockTransport`
(no network): success draft, malformed/schema-invalid reply,
token-count validation, timeout/429/5xx failover, no key/prompt/body
in errors or logs. Cache/UI notes: the factory cache (key digests,
never keys) and circuit breaker need no change; update the disclosure
wording above and in privacy/legal i18n (en+ur) if the paid tier's
data-use terms differ, and re-check daily quota / concurrency /
budget against the paid plan. The verifier, contracts, fallback, and
UI do not change.
