"""Gemini free-tier LLM adapter — the primary provider (FR-11).

POST {base_url}/models/{model}:generateContent with the key in the
`x-goog-api-key` header (never in the URL or logs), JSON response mode
with the shared statements schema, and the config timeout. Disclosure:
Gemini's free tier uses submitted content to improve Google products
and human review is possible; only verified public figures and the
user's question are sent, never personal data. See adapters/README.md.
"""

from typing import Any

import httpx

from app.modules.m7_explain_verify.adapters.http_llm_adapter import (
    HttpLlmAdapter,
    validate_token_count,
)
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmProviderError
from app.modules.m7_explain_verify.adapters.prompt_builder import (
    STATEMENTS_JSON_SCHEMA,
)
from app.modules.m7_explain_verify.adapters.provider_config import (
    LlmProviderSettings,
    LlmSettings,
)
from app.modules.m7_explain_verify.adapters.provider_http import post_provider_json


def _gemini_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Translate the shared JSON Schema to Gemini's Schema dialect.

    Gemini uses uppercase type names and `nullable`; enum and required
    carry over unchanged.
    """
    converted: dict[str, Any] = {}
    for key, value in schema.items():
        if key == "type" and isinstance(value, str):
            converted[key] = value.upper()
        elif key == "properties" and isinstance(value, dict):
            converted[key] = {name: _gemini_schema(sub) for name, sub in value.items()}
        elif key == "items" and isinstance(value, dict):
            converted[key] = _gemini_schema(value)
        else:
            converted[key] = value
    return converted


class GeminiLlmAdapter(HttpLlmAdapter):
    """Explain verified figures with Gemini; fail over on any error."""

    def __init__(
        self,
        llm_settings: LlmSettings,
        api_key: str,
        http_client: httpx.Client | None = None,
        provider_settings: LlmProviderSettings | None = None,
    ) -> None:
        super().__init__(
            provider_settings or llm_settings.provider("gemini"),
            llm_settings,
            api_key,
            http_client,
        )

    def _call_provider(self, prompt_text: str, timeout_seconds: float) -> tuple[str, int, int, str]:
        settings = self._provider_settings
        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt_text}]}],
            "generationConfig": {
                "temperature": self._llm_settings.temperature,
                "maxOutputTokens": self._llm_settings.max_output_tokens,
                "responseMimeType": "application/json",
                "responseSchema": _gemini_schema(STATEMENTS_JSON_SCHEMA),
            },
        }
        body = post_provider_json(
            self._client,
            provider=self.provider,
            url=f"{settings.base_url}/models/{settings.model}:generateContent",
            headers={"x-goog-api-key": self._api_key},
            payload=payload,
            timeout_seconds=timeout_seconds,
            allowed_hosts=frozenset({"generativelanguage.googleapis.com"}),  # SSRF pin (P10-009)
        )
        # Usage is validated first so a later reply-shape failure still
        # records the tokens the provider reported consuming.
        usage = body.get("usageMetadata")
        input_tokens = output_tokens = 0
        if isinstance(usage, dict):
            input_tokens = validate_token_count(usage.get("promptTokenCount"), self.provider)
            output_tokens = validate_token_count(usage.get("candidatesTokenCount"), self.provider)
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
        returned_model = body.get("modelVersion")
        return (
            text,
            input_tokens,
            output_tokens,
            returned_model if isinstance(returned_model, str) else "",
        )

    def _reply_text(self, body: dict[str, Any]) -> str:
        candidates = body.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise LlmProviderError(self.provider, "empty_response")
        first = candidates[0]
        content = first.get("content") if isinstance(first, dict) else None
        parts = content.get("parts") if isinstance(content, dict) else None
        if not isinstance(parts, list):
            raise LlmProviderError(self.provider, "empty_response")
        texts = [
            part["text"]
            for part in parts
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        ]
        if not texts:
            raise LlmProviderError(self.provider, "empty_response")
        return "".join(texts)
