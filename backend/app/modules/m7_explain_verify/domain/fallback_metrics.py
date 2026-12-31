"""Deterministic-fallback frequency and reason recording (P08-019).

One job: count how often the deterministic fallback answered instead
of a verified draft, and why — genuine failure only (no provider,
provider error, verification blocked, quota, model unavailable),
never as a silent default. Counts are process-local and carry no
question text, user id or personal data.
"""

from __future__ import annotations

import threading
from collections import Counter
from dataclasses import dataclass

FALLBACK_REASONS: tuple[str, ...] = (
    "no_provider",
    "provider_error",
    "verification_blocked",
    "quota_reached",
    "model_unavailable",
    "stale_index",
    "conflicting_evidence",
    "denied_source",
)


@dataclass(frozen=True)
class FallbackSnapshot:
    """Fallback counts by reason plus verified-answer count."""

    verified: int
    fallback_by_reason: dict[str, int]

    @property
    def fallback_total(self) -> int:
        """Total fallback answers across all reasons."""
        return sum(self.fallback_by_reason.values())

    @property
    def fallback_rate(self) -> float:
        """Fallback share of all answers (0 when nothing answered)."""
        total = self.verified + self.fallback_total
        return round(self.fallback_total / total, 4) if total else 0.0


class FallbackMetrics:
    """Thread-safe counter; reasons outside the allowlist are refused."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._verified = 0
        self._fallback: Counter[str] = Counter()

    def record_verified(self) -> None:
        """One answer passed verification and was displayed."""
        with self._lock:
            self._verified += 1

    def record_fallback(self, reason: str) -> None:
        """One genuine-failure fallback, with its named reason."""
        if reason not in FALLBACK_REASONS:
            raise ValueError(f"unknown fallback reason {reason!r}")
        with self._lock:
            self._fallback[reason] += 1

    def snapshot(self) -> FallbackSnapshot:
        """A copy of the current counts."""
        with self._lock:
            return FallbackSnapshot(self._verified, dict(self._fallback))

    def reset(self) -> None:
        """Clear counts (tests and process restart only)."""
        with self._lock:
            self._verified = 0
            self._fallback.clear()
