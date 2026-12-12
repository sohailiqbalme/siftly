"""Per-user rate limits for the M8 assistant endpoints (FR-22, FR-23.7).

Reuses the shared sliding-window limiter primitive, keyed by the
logged-in user (every M8 endpoint requires login). Voice transcription
is limited more tightly than typed asks because each call spends
provider quota. Limits live in config/rate_limits.yaml
(`assistant_ask` / `assistant_voice` sections, provisional —
TODO(supervisor) to confirm the numbers); a missing or malformed
section falls back to the provisional defaults below, never to no
limit. Exceeding one raises the standard bilingual `rate_limited`
error (429).
"""

from app.core.config import rate_limit_from_config
from app.core.security import SlidingWindowRateLimiter
from app.modules.m8_assistant.domain.errors import AssistantDomainError

# Provisional defaults, used only when config/rate_limits.yaml has no
# valid assistant_ask/assistant_voice section. TODO(supervisor).
DEFAULT_ASK_MAX_REQUESTS_PER_MINUTE = 30
DEFAULT_VOICE_MAX_REQUESTS_PER_MINUTE = 10

_ask_max, _ask_window = rate_limit_from_config(
    "assistant_ask", default_max_requests=DEFAULT_ASK_MAX_REQUESTS_PER_MINUTE
)
_voice_max, _voice_window = rate_limit_from_config(
    "assistant_voice", default_max_requests=DEFAULT_VOICE_MAX_REQUESTS_PER_MINUTE
)
ASK_MAX_REQUESTS_PER_MINUTE = _ask_max
VOICE_MAX_REQUESTS_PER_MINUTE = _voice_max

_ask_limiter = SlidingWindowRateLimiter(max_requests=_ask_max, window_seconds=_ask_window)
_voice_limiter = SlidingWindowRateLimiter(max_requests=_voice_max, window_seconds=_voice_window)


def check_ask_rate_limit(user_id: str) -> None:
    """Raise `rate_limited` (429) when this user asks too often."""
    if not _ask_limiter.allow(f"ask:{user_id}"):
        raise AssistantDomainError("rate_limited", 429)


def check_voice_rate_limit(user_id: str) -> None:
    """Raise `rate_limited` (429) when this user transcribes too often.

    Shared by the voice-ask and transcribe-only endpoints, so the two
    paths cannot be alternated to double the transcription quota.
    """
    if not _voice_limiter.allow(f"voice:{user_id}"):
        raise AssistantDomainError("rate_limited", 429)
