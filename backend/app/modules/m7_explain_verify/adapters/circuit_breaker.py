"""Per-provider circuit breaker for LLM failover (FR-24).

After `failure_threshold` consecutive failures a provider is skipped
for `cooldown_seconds`, so a dead or rate-limited free tier does not
add its timeout to every answer. After the cooldown exactly one trial
call is allowed (half-open): concurrent callers are turned away while
the trial is in flight, success closes the breaker, failure reopens
it for another cooldown. All state changes hold a lock, so a cached
failover adapter is safe under concurrent requests. The clock is
injectable so tests never sleep.
"""

import threading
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
        self._lock = threading.Lock()
        self._consecutive_failures = 0
        self._open_until: float | None = None
        self._trial_in_flight = False

    def allow(self) -> bool:
        """True when a call may be attempted now.

        In the half-open state (cooldown elapsed) the first caller
        claims the single trial slot; every other caller is refused
        until the trial records success or failure (or is abandoned).
        """
        with self._lock:
            if self._open_until is None:
                return True
            if self._clock() < self._open_until:
                return False
            if self._trial_in_flight:
                return False
            self._trial_in_flight = True
            return True

    def abandon_trial(self) -> None:
        """Release a claimed half-open trial that was never attempted."""
        with self._lock:
            self._trial_in_flight = False

    def record_success(self) -> None:
        """Close the breaker and forget past failures."""
        with self._lock:
            self._consecutive_failures = 0
            self._open_until = None
            self._trial_in_flight = False

    def record_failure(self) -> None:
        """Count a failure; open (or reopen) the breaker at the threshold."""
        with self._lock:
            self._trial_in_flight = False
            self._consecutive_failures += 1
            if self._consecutive_failures >= self._threshold:
                self._open_until = self._clock() + self._cooldown
