"""Daily LLM call quota guard (FR-24, free-tier protection).

A process-local counter caps how many real LLM generations one UTC
day may start. Past the cap, explanations use the deterministic
fallback — the answer still works, the free-tier quota is protected,
and no unverified text is ever shown. The cap lives in
config/providers.yaml (`llm.daily_call_quota`, provisional —
TODO(supervisor) to confirm the number); the clock is injectable so
tests never wait for midnight.

Counting semantics (RM-03): one unit per logical generation admitted
through a default (configured-provider) adapter path, acquired before
the first provider attempt. Retries and failover attempts inside that
one generation do not recount; a generation that then fails, is
blocked by the verifier, or falls back still counts, because provider
work was started. Deterministic answers and explicitly injected test
adapters acquire nothing. When the cap is exhausted the caller returns
the deterministic fallback without calling any provider.
"""

import threading
from collections.abc import Callable
from datetime import UTC, date, datetime

from app.core.config import load_domain_config

# Provisional default, used only when config/providers.yaml has no
# valid llm.daily_call_quota. Sized to stay inside free-tier daily
# limits with headroom for failover. TODO(supervisor): confirm.
DEFAULT_DAILY_LLM_CALL_QUOTA = 500


def configured_daily_quota() -> int:
    """The daily cap from config/providers.yaml, or the provisional default.

    A missing or malformed value falls back to the default cap — the
    guard must never silently become unlimited.
    """
    try:
        llm = load_domain_config("providers.yaml").get("llm")
    except (OSError, ValueError):
        return DEFAULT_DAILY_LLM_CALL_QUOTA
    if not isinstance(llm, dict):
        return DEFAULT_DAILY_LLM_CALL_QUOTA
    value = llm.get("daily_call_quota")
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return DEFAULT_DAILY_LLM_CALL_QUOTA
    return value


class DailyLlmQuota:
    """Thread-safe per-UTC-day counter of started LLM generations."""

    def __init__(
        self,
        daily_cap: int | None = None,
        today: Callable[[], date] = lambda: datetime.now(UTC).date(),
    ) -> None:
        self._daily_cap = max(0, configured_daily_quota() if daily_cap is None else daily_cap)
        self._today = today
        self._lock = threading.Lock()
        self._day: date | None = None
        self._count = 0

    def try_acquire(self) -> bool:
        """Record one generation start; False when today's cap is reached."""
        with self._lock:
            today = self._today()
            if today != self._day:
                self._day = today
                self._count = 0
            if self._count >= self._daily_cap:
                return False
            self._count += 1
            return True
