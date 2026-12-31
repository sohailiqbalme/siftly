"""Local LLM adapter — any OpenAI-compatible server you run (FR-11).

POST {base_url}/chat/completions, the same request/reply shape as the
Groq adapter, so Ollama, llama.cpp (`llama-server`), LM Studio, or any
other OpenAI-compatible local server works behind the same `LlmAdapter`
port with no verifier, prompt, or fallback change. URL, model,
timeouts, and token limit come from config/llm.yaml (`local` section,
parsed by local_llm_config.py); no server or model name is hard-coded
here. The server is optional and off by default: it is used only when
config/providers.yaml names `local` as primary or backup AND
config/llm.yaml enables it.

Privacy: the base URL must be loopback unless config explicitly sets
`allow_non_local: true` (then HTTPS is required) — checked again at
construction, before any request exists, so verified evidence and the
user's question cannot be sent to a remote host by a mistyped config.
The shared HTTP client does not follow redirects and ignores proxy
environment variables, so a local server cannot bounce the request
elsewhere either. Most local servers need no key; if yours does, put
it in .env as LOCAL_SERVER_API_KEY — it travels in a Bearer header only,
never in the URL or logs. Cost is 0 and the shadow cost is 0: the
model runs on the user's own machine. See adapters/README.md and
docs/07-delivery/local-model-setup.md.
"""

from dataclasses import replace
from decimal import Decimal
from typing import Any

import httpx

from app.core.security_guards import outbound_host
from app.modules.m7_explain_verify.adapters.http_llm_adapter import (
    HttpLlmAdapter,
    validate_token_count,
)
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmProviderError
from app.modules.m7_explain_verify.adapters.local_llm_config import (
    LocalLlmSettings,
    validate_local_base_url,
)
from app.modules.m7_explain_verify.adapters.provider_config import (
    LlmProviderSettings,
    LlmSettings,
)
from app.modules.m7_explain_verify.adapters.provider_http import post_provider_json


class LocalLlmAdapter(HttpLlmAdapter):
    """Explain verified figures with a local server; fail over on error."""

    def __init__(
        self,
        llm_settings: LlmSettings,
        api_key: str = "",
        http_client: httpx.Client | None = None,
        local_settings: LocalLlmSettings | None = None,
    ) -> None:
        local = local_settings if local_settings is not None else llm_settings.local
        if local is None or not local.enabled:
            raise ValueError("local LLM is not enabled in config/llm.yaml")
        if not local.model.strip():
            raise ValueError("llm.yaml local.model must name a model when local is enabled")
        # Defence in depth: locality is re-checked here even though the
        # config parser already checked it, so a hand-built settings
        # object cannot point evidence at a remote host either.
        base_url = validate_local_base_url(local.base_url, allow_non_local=local.allow_non_local)
        provider_settings = LlmProviderSettings(
            provider="local",
            model=local.model.strip(),
            base_url=base_url,
            timeout_seconds=local.timeout_seconds,
            shadow_input_usd_per_1m=Decimal("0"),
            shadow_output_usd_per_1m=Decimal("0"),
        )
        # The local token limit, temperature, and concurrency cap from
        # config/llm.yaml replace the shared free-tier values for this
        # adapter only; Gemini/Groq keep theirs.
        shared = replace(
            llm_settings,
            max_output_tokens=local.max_output_tokens,
            temperature=local.temperature,
            max_concurrent_calls=local.max_concurrent_calls,
        )
        super().__init__(provider_settings, shared, api_key.strip(), http_client)
        self._local_settings = local

    def _call_provider(self, prompt_text: str, timeout_seconds: float) -> tuple[str, int, int, str]:
        settings = self._provider_settings
        payload: dict[str, Any] = {
            "model": settings.model,
            "messages": [{"role": "user", "content": prompt_text}],
            "temperature": self._llm_settings.temperature,
            "max_tokens": self._llm_settings.max_output_tokens,
            "stream": False,
        }
        if self._local_settings.request_json_object:
            # Some local servers reject response_format; config can turn
            # it off. The reply is parsed as JSON statements either way.
            payload["response_format"] = {"type": "json_object"}
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        body = post_provider_json(
            self._client,
            provider=self.provider,
            url=f"{settings.base_url}/chat/completions",
            headers=headers,
            payload=payload,
            timeout_seconds=timeout_seconds,
            allowed_hosts=frozenset({outbound_host(settings.base_url)}),
            allow_loopback_http=True,
        )
        # Usage is validated first so a later reply-shape failure still
        # records the tokens the server reported. Many local servers
        # report no usage at all; that records 0, never an invented count.
        usage = body.get("usage")
        input_tokens = output_tokens = 0
        if isinstance(usage, dict):
            input_tokens = validate_token_count(usage.get("prompt_tokens"), self.provider)
            output_tokens = validate_token_count(usage.get("completion_tokens"), self.provider)
        elif usage is not None:
            raise LlmProviderError(self.provider, "invalid_token_usage")
        try:
            text = self._reply_text(body)
        except LlmProviderError as exc:
            raise LlmProviderError(
                exc.provider,
                exc.reason,
                exc.status_code,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            ) from exc
        returned_model = body.get("model")
        return (
            text,
            input_tokens,
            output_tokens,
            returned_model if isinstance(returned_model, str) else "",
        )

    def _reply_text(self, body: dict[str, Any]) -> str:
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LlmProviderError(self.provider, "empty_response")
        first = choices[0]
        message = first.get("message") if isinstance(first, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise LlmProviderError(self.provider, "empty_response")
        return content
