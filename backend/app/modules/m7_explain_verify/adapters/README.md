# M7 LLM adapters — free providers behind one port

The LLM only explains verified figures. Every adapter implements the
`LlmAdapter` protocol in `llm_adapter.py`: it receives an `LlmPrompt`
(verified evidence, verified findings, the user's question — nothing
else) and returns typed statements that the claim verifier checks
before anything is shown. No adapter calculates or invents numbers.

## Providers (free tiers, no budget)

Selection and models live in `config/providers.yaml` (`llm` section);
keys live in `.env` only (`GEMINI_API_KEY`, `GROQ_API_KEY`), sent in
headers, never in URLs or logs.

- **Gemini (primary)** — `gemini_llm_adapter.py`, `generateContent`
  with JSON response mode + the shared statements schema.
- **Groq (backup)** — `groq_llm_adapter.py`, OpenAI-compatible
  `chat/completions` with JSON-object response mode.
- **Failover** — `failover_llm_adapter.py`: primary, then backup, on
  429 / 5xx / timeout / network / schema-invalid replies, inside the
  config time budget (Gemini 7s + Groq 4s of a 12s budget), with a
  per-provider circuit breaker (config threshold/cooldown).
- **One key only** — that provider alone. **No keys, or both down** —
  the deterministic fallback template answers. There is no fake draft
  in production; `FakeLlmAdapter` exists for tests only and is used
  only when a caller injects it explicitly.

Both providers share one prompt builder (`prompt_builder.py`) and one
reply parser (`draft_parser.py`): JSON statements only
(`plain|number|evaluative|causal`), numbers copied character for
character from the evidence result strings, answer in the question's
language (English or Urdu), no advice, no prediction.

## Disclosure — read before enabling keys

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

## Adopting a paid provider later

No redesign: write one new adapter class implementing `LlmAdapter`
(reuse `HttpLlmAdapter`, `prompt_builder.py`, and `draft_parser.py`),
add its model/timeout/shadow-or-real prices to `config/providers.yaml`,
put its key in `.env`, and name it primary/backup in config. The
verifier, contracts, fallback, and UI do not change.
