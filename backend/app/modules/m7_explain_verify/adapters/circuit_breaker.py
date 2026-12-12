"""Per-provider circuit breaker for LLM failover (FR-24).

After `failure_threshold` consecutive failures a provider is skipped
for `cooldown_seconds`, so a dead or rate-limited free tier does not
add its timeout to every answer. After the cooldown one trial call is
allowed; success closes the breaker, failure reopens it. The clock is
injectable so tests never sleep.
"""

import time
from collections.abc import Callable


class CircuitBreaker:
    """Skip a failing provider for a cooldown, then allow one trial."""

    def __init__(
        self,
        failure_threshold: int,
        cooldown_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._threshold = max(1, failure_threshold)
        self._cooldown = cooldown_seconds
        self._clock = clock
        self._consecutive_failures = 0
        self._open_until: float | None = None

    def allow(self) -> bool:
        """True when a call may be attempted now."""
        if self._open_until is None:
            return True
        return self._clock() >= self._open_until

    def record_success(self) -> None:
        """Close the breaker and forget past failures."""
        self._consecutive_failures = 0
        self._open_until = None

    def record_failure(self) -> None:
        """Count a failure; open the breaker at the threshold."""
        self._consecutive_failures += 1
        if self._consecutive_failures >= self._threshold:
            self._open_until = self._clock() + self._cooldown
