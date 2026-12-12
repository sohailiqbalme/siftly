"""Structured NFR-9 log line for one LLM call attempt (FR-11, M7-07).

One log line per attempt, carrying the model name and version, token
use, response time and estimated cost from the `LlmCallRecord`. Real
provider attempts add the fields the shared contract has no room for:
provider, input/output tokens, shadow cost (what the same tokens would
cost on a paid tier) with its price-table version, and the failure
category when the attempt failed. The original field order is kept so
existing log readers still parse the line. No API key, prompt text, or
personal data is ever logged. The JSON log formatter writes the
message as-is, so the fields travel as `key=value` pairs.
"""

import logging
from decimal import Decimal

from app.contracts.assistant import LlmCallRecord

logger = logging.getLogger(__name__)


def log_llm_call(
    record: LlmCallRecord,
    *,
    provider: str | None = None,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    shadow_cost_usd: Decimal | None = None,
    shadow_price_version: str | None = None,
    error: str | None = None,
) -> None:
    """Log one LLM call attempt with its NFR-9 fields."""
    extras = ""
    if provider is not None:
        extras += f" provider={provider}"
    if input_tokens is not None:
        extras += f" input_tokens={input_tokens}"
    if output_tokens is not None:
        extras += f" output_tokens={output_tokens}"
    if shadow_cost_usd is not None:
        extras += f" shadow_cost_usd={shadow_cost_usd}"
    if shadow_price_version:
        extras += f" shadow_price_version={shadow_price_version}"
    if error is not None:
        extras += f" error={error}"
    logger.info(
        "llm_call model=%s version=%s tokens=%d response_ms=%.1f estimated_cost=%s %s%s",
        record.model_name,
        record.model_version,
        record.tokens_used,
        record.response_ms,
        record.estimated_cost,
        record.currency,
        extras,
    )
