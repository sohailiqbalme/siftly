# Local model setup (optional, free, on your own machine)

The explanation layer can use a model running on your own computer
instead of (or before/after) the Gemini/Groq free tiers. It sits
behind the same LLM port: same prompt (verified figures + your
question only), same claim verifier, same scope guard, same
deterministic fallback when it fails or invents a number. Nothing
about the answers' rules changes — a local model is never a source of
facts, gives no advice, and every number it writes is still checked
against Evidence before display.

It is **off by default**. Turning it on is two config edits (below);
turning it off again is the same two edits in reverse.

> Before you download anything: check the model's current availability
> and licence yourself on its official page, and check the server
> tool's current download and terms the same way. Model names,
> licences, and download pages change; this document does not promise
> any of them. Only use a model whose licence allows your use.

## What you need

Any server that speaks the OpenAI-compatible `POST /v1/chat/completions`
shape, for example:

- **Ollama** — easiest start. Default local endpoint
  `http://127.0.0.1:11434/v1`.
- **llama.cpp** (`llama-server`) — lightest, more manual. You choose
  the port, for example `http://127.0.0.1:8080/v1`.
- **LM Studio** — desktop app with a local server toggle. Default
  local endpoint `http://127.0.0.1:1234/v1`.

Bind the server to `127.0.0.1` (loopback), not `0.0.0.0`, unless you
understand the exposure: a server bound to all interfaces can be
reached by other devices on your network. This app refuses non-loopback
URLs by default (see "Locality" below), but that protects the app's
requests, not your server from everyone else.

## Small models to try (check availability/licence yourself)

Pick a small instruct model first. Rough sizes are for 4-bit
quantised weights only — the running server also needs memory for the
context (KV cache), itself, the backend, and your operating system,
so real use is higher. Check the exact size on the model page.

| Size class | Examples to look up | Rough 4-bit weights | Honest expectation |
|---|---|---|---|
| ~3B | Llama 3.2 3B Instruct, Qwen2.5 3B Instruct | ~2 GB | Fits comfortably in 8 GB. Weakest JSON discipline and Urdu; the verifier will block more drafts and the fallback will answer more often. |
| ~4B | Gemma 3 4B IT, Phi-4-mini Instruct | ~2.5–3 GB | Still OK in 8 GB with a modest context length. |
| ~7–8B | Qwen2.5 7B Instruct, Llama 3.1 8B Instruct | ~4.5–5 GB | Tight in 8 GB total RAM: expect swapping/slowness once the OS, backend, browser, and context are counted. Prefer a 3–4B model on an 8 GB machine; try 7–8B only if you can close other things and keep the context short. |

Honest limits, whichever you pick:

- **Speed:** on CPU-only hardware a small model can take tens of
  seconds for one explanation. The default local timeout in
  `config/llm.yaml` is 60 s per attempt for this reason; raise it if
  your machine is slower, and expect the fallback whenever it times out.
- **Quality:** small models follow the JSON-statements format less
  reliably and write weaker Urdu than the hosted free tiers. A blocked
  draft is the system working as designed — the deterministic fallback
  answers instead. It is not a reason to weaken the verifier.
- **Memory:** weights + context + server + backend + OS must fit in
  RAM together. If the machine starts swapping, use a smaller model
  or a shorter context in your server settings.
- **No advice/score change:** the model only explains verified
  figures. It cannot add facts, scores, rankings, or advice; the
  verifier and scope guard block that text whoever produced it.

## Install and run — Mac

1. Install one server from its official site (Ollama or LM Studio are
   the simplest on a Mac; llama.cpp can be built or downloaded from
   its project page). Verify the download source yourself.
2. Get a model:
   - Ollama: `ollama pull <model-name>` then keep `ollama serve`
     running (the app usually runs it for you).
   - LM Studio: download the model in the app, load it, and start the
     local server from the Developer/Server tab.
   - llama.cpp: download a GGUF model file, then
     `llama-server -m <model-file.gguf> --host 127.0.0.1 --port 8080`.
3. Note the exact model name the server serves (for Ollama/LM Studio
   it is the name you pulled/loaded; for llama.cpp it is usually the
   model file name or the alias you set). That exact string goes in
   `config/llm.yaml`.

Apple Silicon Macs run these models on the GPU and are much faster
than CPU-only machines; the memory table above still applies to the
unified RAM.

## Install and run — Linux with 8 GB RAM

1. Install one server from its official source (your distribution's
   packages, the project's release page, or its documented installer).
   Verify the source yourself; do not pipe an untrusted script into a
   shell.
2. Get a model the same way as on Mac (`ollama pull <model-name>`, or
   a GGUF file for `llama-server -m <file> --host 127.0.0.1 --port 8080`).
   LM Studio's Linux availability has changed over time — check its
   site before planning around it.
3. On 8 GB, start with a ~3–4B model, keep the server context length
   modest, and close heavy applications while testing. Watch memory
   with `free -h` / `htop` while a question runs; if swap use climbs,
   the model is too big for this machine.
4. CPU-only generation is slow. That is expected, not a bug: the
   timeout and fallback exist for it.

## Turn it on in this app

1. In `config/llm.yaml`, under `local:` set:
   - `enabled: true`
   - `base_url:` your server's loopback endpoint (examples are in the
     file's comments)
   - `model:` the exact served model name
   - Adjust `timeout_seconds` / `total_budget_seconds` /
     `max_output_tokens` if your machine needs it. If your server
     rejects `response_format`, set `request_json_object: false` —
     the reply is still parsed and verified as JSON statements.
2. In `config/providers.yaml`, name it: `llm.primary: local` (try the
   local model first, Groq/Gemini backup if you keep one named and
   keyed) or `llm.backup: local` (hosted first, local as backup).
   Naming `local` while `config/llm.yaml` disables it fails closed to
   the deterministic fallback — it never silently uses another provider.
3. Most local servers need no key. If yours requires one, put it in
   `.env` as `LOCAL_SERVER_API_KEY` (never in a config file, never in
   Git). It is sent in a Bearer header only.
4. Restart the backend so it reads the new config.

The daily LLM quota (`llm.daily_call_quota` in `config/providers.yaml`)
still applies to local generations; raise it there if you rely on the
local model heavily. The NFR-9 log records `provider=local` with cost
and shadow cost 0.

## Check it works

Write a question to a file and run:

```sh
echo "What is the net margin?" > /tmp/question.txt
scripts/run_local_model_check.sh /tmp/question.txt
```

The question is sent with **no company evidence**, so a correct model
answers with plain not-available wording and any invented number is
blocked by the verifier. The result (including the git HEAD, the
config used — never the key — and each statement's verifier outcome)
is saved under `docs/05-quality/local-model-check-*.txt`. Review that
file before committing it if your question is private. If the server
is not running or local is not enabled, the file honestly records
"not run" and why.

This check proves the server, model name, JSON shape, and verifier
path. It does not prove number handling with real evidence — the
fake-server unit tests
(`backend/tests/unit/m7_explain_verify/test_local_llm_adapter.py`,
test-only, no network) cover that, and a real company explanation in
the app is the final proof on your machine.

## Locality (why evidence stays on your machine)

- `base_url` must be loopback (`127.0.0.1`, `::1`, `localhost`, or a
  `*.localhost` name). LAN addresses and other hostnames are rejected
  at config load and again when the adapter is built, before any
  request exists. Hostnames are never resolved to test locality, so
  use `127.0.0.1`, not a machine name.
- The only override is explicit: `allow_non_local: true` in
  `config/llm.yaml`, and even then the URL must be HTTPS. Setting it
  means verified evidence and questions leave this machine for that
  host — only set it if that is truly what you mean.
- Redirects are not followed and proxy environment variables are
  ignored for these calls, so a local server cannot bounce a request
  to a remote host.
- Credentials, query strings, and fragments in `base_url` are rejected.

## Troubleshooting

- **"not run: local server did not answer"** — the server is not
  running, is on a different port, or the model is not loaded. Check
  the server first, then `base_url`.
- **HTTP 404 from the server** — usually the model name in
  `config/llm.yaml` does not match the served name, or the endpoint
  path is wrong (it must end at the OpenAI-compatible base, typically
  `/v1`).
- **HTTP 400** — try `request_json_object: false`; some servers reject
  `response_format`.
- **Timeouts / fallback answers** — the model is too slow or too big
  for the machine, or its drafts keep failing verification. Try a
  smaller model, a longer `timeout_seconds`, or accept the fallback.
  Do not weaken the verifier to make a small model pass.
- **Config error in the backend log** — read it literally: it names
  the `config/llm.yaml` field that is wrong. Malformed local config
  fails closed to the fallback; Gemini/Groq are unaffected when
  `local` is not named in `config/providers.yaml`.
