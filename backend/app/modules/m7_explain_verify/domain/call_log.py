"""Structured NFR-9 log line for one LLM call (FR-11, M7-07).

One log line per call, carrying the model name and version, token use,
response time and estimated cost from the `LlmCallRecord`. The JSON log
formatter writes the message as-is, so the fields travel as `key=value`
pairs in the message itself.
"""

import logging

from app.contracts.assistant import LlmCallRecord

logger = logging.getLogger(__name__)


def log_llm_call(record: LlmCallRecord) -> None:
    """Log one LLM call with its NFR-9 fields."""
    logger.info(
        "llm_call model=%s version=%s tokens=%d response_ms=%.1f "
        "estimated_cost=%s %s",
        record.model_name,
        record.model_version,
        record.tokens_used,
        record.response_ms,
        record.estimated_cost,
        record.currency,
    )
