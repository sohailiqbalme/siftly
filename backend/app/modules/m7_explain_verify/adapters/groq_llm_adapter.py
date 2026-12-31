"""Groq free-tier LLM adapter — the backup provider (FR-11).

POST {base_url}/chat/completions (OpenAI-compatible) with the key as a
Bearer header, JSON-object response mode, and the config timeout. The
reply shape is enforced by pydantic parsing, so a schema-invalid reply
is a provider failure and the caller falls back. Groq states it does
not train on submitted data; logs are possible unless zero-retention
is enabled on the account. Only verified figures and the question are
sent, never personal data. See adapters/README.md.
"""

from typing import Any

import httpx

from app.modules.m7_explain_verify.adapters.http_llm_adapter import (
    HttpLlmAdapter,
    validate_token_count,
)
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmProviderError
from app.modules.m7_explain_verify.adapters.provider_config import (
    LlmProviderSettings,
    LlmSettings,
)
from app.modules.m7_explain_verify.adapters.provider_http import post_provider_json


class GroqLlmAdapter(HttpLlmAdapter):
    """Explain verified figures with Groq; fail over on any error."""

    def __init__(
        self,
        llm_settings: LlmSettings,
        api_key: str,
        http_client: httpx.Client | None = None,
        provider_settings: LlmProviderSettings | None = None,
    ) -> None:
        super().__init__(
            provider_settings or llm_settings.provider("groq"),
            llm_settings,
            api_key,
            http_client,
        )

    def _call_provider(self, prompt_text: str, timeout_seconds: float) -> tuple[str, int, int, str]:
        settings = self._provider_settings
        payload: dict[str, Any] = {
            "model": settings.model,
            "messages": [{"role": "user", "content": prompt_text}],
            "temperature": self._llm_settings.temperature,
            "max_tokens": self._llm_settings.max_output_tokens,
            "response_format": {"type": "json_object"},
        }
        if settings.model.startswith("openai/gpt-oss"):
            payload["reasoning_effort"] = "low"
        body = post_provider_json(
            self._client,
            provider=self.provider,
            url=f"{settings.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self._api_key}"},
            payload=payload,
            timeout_seconds=timeout_seconds,
            allowed_hosts=frozenset({"api.groq.com"}),  # SSRF pin (P10-009)
        )
        # Usage is validated first so a later reply-shape failure still
        # records the tokens the provider reported consuming.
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
