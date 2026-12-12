"""Macro snapshot service: combine sources, cache in-process, fail closed.

One job: ask every MacroDataSource for its indicators, turn a source-level
failure into per-indicator unavailable entries for exactly that source, fill
any missing canonical id as unavailable, order by the canonical display
order, and cache the whole snapshot for the configured TTL (macro series
move daily at most; BLS unregistered quota is 25 queries/day). No database
storage — fetch-through with cache, per spec.
"""

import logging
import threading
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from app.contracts.macro import (
    MACRO_INDICATOR_IDS,
    MacroIndicator,
    MacroSnapshot,
    MacroUnavailable,
)
from app.modules.m1_acquisition.domain.macro_port import MacroDataSource

logger = logging.getLogger(__name__)


class MacroService:
    """Cached, fail-closed combination of macro sources."""

    def __init__(
        self,
        sources: Sequence[MacroDataSource],
        *,
        cache_ttl_seconds: float = 21600.0,
        clock_fn: Callable[[], float] = time.monotonic,
        now_fn: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._sources = list(sources)
        self._cache_ttl = max(0.0, cache_ttl_seconds)
        self._clock = clock_fn
        self._now = now_fn
        self._lock = threading.Lock()
        self._cached: MacroSnapshot | None = None
        self._cached_at: float | None = None

    def get_snapshot(self) -> MacroSnapshot:
        """Return the cached snapshot, refreshing it after the TTL."""
        with self._lock:
            now = self._clock()
            if (
                self._cached is not None
                and self._cached_at is not None
                and now - self._cached_at < self._cache_ttl
            ):
                return self._cached
            snapshot = self._fetch_all()
            self._cached = snapshot
            self._cached_at = now
            return snapshot

    def _fetch_all(self) -> MacroSnapshot:
        retrieved_at = self._now()
        indicators: dict[str, MacroIndicator] = {}
        unavailable: dict[str, MacroUnavailable] = {}
        owner: dict[str, str] = {}
        for source in self._sources:
            for indicator_id in source.indicator_ids:
                owner[indicator_id] = source.source_name
            try:
                partial = source.fetch_snapshot(retrieved_at)
            except Exception as exc:  # one source down != all down (FR-24)
                logger.warning(
                    "macro source %s unavailable (%s)",
                    source.source_name,
                    type(exc).__name__,
                )
                for indicator_id in source.indicator_ids:
                    unavailable[indicator_id] = MacroUnavailable(
                        id=indicator_id,
                        source=source.source_name,
                        reason=f"{source.source_name} data could not be retrieved.",
                    )
                continue
            for indicator in partial.indicators:
                if indicator.id in source.indicator_ids:
                    indicators[indicator.id] = indicator
                    unavailable.pop(indicator.id, None)
            for entry in partial.unavailable:
                if entry.id in source.indicator_ids and entry.id not in indicators:
                    unavailable[entry.id] = entry
        for indicator_id in MACRO_INDICATOR_IDS:
            if indicator_id not in indicators and indicator_id not in unavailable:
                unavailable[indicator_id] = MacroUnavailable(
                    id=indicator_id,
                    source=owner.get(indicator_id, "unknown"),
                    reason="Indicator was not returned by its source.",
                )
        return MacroSnapshot(
            indicators=[
                indicators[indicator_id]
                for indicator_id in MACRO_INDICATOR_IDS
                if indicator_id in indicators
            ],
            unavailable=[
                unavailable[indicator_id]
                for indicator_id in MACRO_INDICATOR_IDS
                if indicator_id in unavailable
            ],
        )
