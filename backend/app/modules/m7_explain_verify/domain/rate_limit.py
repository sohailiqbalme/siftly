"""Per-IP rate limits for the M7 explain endpoints (FR-22, FR-23.7).

Reuses the shared sliding-window limiter primitive. The explain
endpoints can trigger a real LLM generation, so they are limited more
tightly than the pure verify endpoint. Limits live in
config/rate_limits.yaml (`explain` / `verify` sections, provisional —
TODO(supervisor) to confirm the numbers); a missing or malformed
section falls back to the provisional defaults below, never to no
limit. Exceeding one raises the standard bilingual `rate_limited`
error (429).
"""

from app.core.config import rate_limit_from_config
from app.core.security import SlidingWindowRateLimiter
from app.modules.m7_explain_verify.domain.errors import ExplainDomainError

# Provisional defaults, used only when config/rate_limits.yaml has no
# valid explain/verify section. TODO(supervisor): confirm the numbers.
DEFAULT_EXPLAIN_MAX_REQUESTS_PER_MINUTE = 30
DEFAULT_VERIFY_MAX_REQUESTS_PER_MINUTE = 60

_explain_max, _explain_window = rate_limit_from_config(
    "explain", default_max_requests=DEFAULT_EXPLAIN_MAX_REQUESTS_PER_MINUTE
)
_verify_max, _verify_window = rate_limit_from_config(
    "verify", default_max_requests=DEFAULT_VERIFY_MAX_REQUESTS_PER_MINUTE
)
EXPLAIN_MAX_REQUESTS_PER_MINUTE = _explain_max
VERIFY_MAX_REQUESTS_PER_MINUTE = _verify_max

_explain_limiter = SlidingWindowRateLimiter(
    max_requests=_explain_max, window_seconds=_explain_window
)
_verify_limiter = SlidingWindowRateLimiter(max_requests=_verify_max, window_seconds=_verify_window)


def check_explain_rate_limit(client_ip: str) -> None:
    """Raise `rate_limited` (429) when this IP explains too often."""
    if not _explain_limiter.allow(f"explain:{client_ip}"):
        raise ExplainDomainError("rate_limited", 429)


def check_verify_rate_limit(client_ip: str) -> None:
    """Raise `rate_limited` (429) when this IP verifies too often."""
    if not _verify_limiter.allow(f"verify:{client_ip}"):
        raise ExplainDomainError("rate_limited", 429)
