"""Macro snapshot service: combine sources, cache in-process, fail closed.

One job: ask every MacroDataSource for its indicators, validate each figure
(future/implausible/stale observations become per-indicator unavailable
entries with stable reason codes), turn a source-level failure into
unavailable entries for exactly that source, fill any missing canonical id
as unavailable, stamp market + attribution metadata, order by the canonical
display order, and cache the snapshot. No database storage — fetch-through
with cache, per spec.

Cache behaviour: single-flight (one fetch at a time; the lock is never held
across a fetch, concurrent callers wait for the in-flight result), a full
snapshot is cached for the configured TTL, a partial/failed snapshot only
for the short negative-cache TTL, and the cache timestamp is stamped when
the fetch completes, not when it starts.
"""

import logging
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation

from app.contracts.macro import (
    MACRO_INDICATOR_IDS,
    MACRO_REASON_CODES,
    MacroAttribution,
    MacroIndicator,
    MacroSnapshot,
    MacroUnavailable,
)
from app.modules.m1_acquisition.domain.macro_port import SOURCE_ATTRIBUTIONS, MacroDataSource

logger = logging.getLogger(__name__)

# Expected unit per canonical indicator; a different unit is invalid data.
EXPECTED_UNITS: dict[str, str] = {
    "treasury_2y": "percent",
    "treasury_10y": "percent",
    "treasury_10y_2y_spread": "percentage_points",
    "cpi_yoy": "percent",
    "core_cpi_yoy": "percent",
    "unemployment_rate": "percent",
    "real_gdp_growth": "percent_annual_rate",
    "pce_yoy": "percent",
    "core_pce_yoy": "percent",
}


class MacroService:
    """Cached, fail-closed combination of macro sources for one market."""

    def __init__(
        self,
        sources: Sequence[MacroDataSource],
        *,
        market_code: str = "US",
        cache_ttl_seconds: float = 21600.0,
        negative_cache_ttl_seconds: float = 300.0,
        freshness_days: Mapping[str, int] | None = None,
        plausible_ranges: Mapping[str, tuple[Decimal, Decimal]] | None = None,
        clock_fn: Callable[[], float] = time.monotonic,
        now_fn: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._sources = list(sources)
        self._market_code = market_code.strip().upper()
        self._cache_ttl = max(0.0, cache_ttl_seconds)
        self._negative_cache_ttl = max(0.0, negative_cache_ttl_seconds)
        self._freshness_days = dict(freshness_days or {})
        self._plausible_ranges = dict(plausible_ranges or {})
        self._clock = clock_fn
        self._now = now_fn
        self._lock = threading.Lock()
        self._cached: MacroSnapshot | None = None
        self._cached_at: float | None = None
        self._cached_ttl = 0.0
        self._inflight: threading.Event | None = None

    @property
    def market_code(self) -> str:
        """Market/country this service's sources describe."""
        return self._market_code

    def close(self) -> None:
        """Close every source adapter that owns a client. Safe to repeat."""
        for source in self._sources:
            close = getattr(source, "close", None)
            if callable(close):
                close()

    def get_snapshot(self, market_code: str | None = None) -> MacroSnapshot:
        """Return the cached snapshot for `market_code`, refreshing after TTL.

        A market this service has no sources for fails closed per-indicator
        with ``unsupported_market`` and never fetches or relabels US data.
        """
        requested = (market_code or self._market_code).strip().upper()
        if requested != self._market_code:
            return self._unsupported_market_snapshot(requested)
        while True:
            with self._lock:
                now = self._clock()
                if (
                    self._cached is not None
                    and self._cached_at is not None
                    and now - self._cached_at < self._cached_ttl
                ):
                    return self._cached
                if self._inflight is None:
                    event = threading.Event()
                    self._inflight = event
                    break  # this caller is the single-flight leader
                event = self._inflight
            # Follower: wait outside the lock for the leader's fetch.
            event.wait()
            with self._lock:
                if self._cached is not None:
                    return self._cached
            # Leader failed without caching; loop to become the next leader.
        try:
            snapshot = self._fetch_all()
        except Exception:  # _fetch_all is fail-closed; this is belt-and-braces
            logger.warning("macro snapshot fetch failed unexpectedly")
            snapshot = self._all_unavailable_snapshot("source_unavailable")
        with self._lock:
            self._cached = snapshot
            # Stamp after the fetch completes, never at fetch start.
            self._cached_at = self._clock()
            # A snapshot whose only gaps are permanent not_configured entries
            # (e.g. no BEA key yet) keeps the full TTL so quota-limited
            # sources are not refetched every few minutes; transient
            # failures use the short negative-cache TTL.
            transient = any(entry.reason_code != "not_configured" for entry in snapshot.unavailable)
            self._cached_ttl = self._negative_cache_ttl if transient else self._cache_ttl
            self._inflight = None
            event.set()
        return snapshot

    def _unsupported_market_snapshot(self, market_code: str) -> MacroSnapshot:
        owners = self._owners()
        return MacroSnapshot(
            indicators=[],
            unavailable=[
                self._unavailable(
                    indicator_id,
                    owners.get(indicator_id, "unknown"),
                    "unsupported_market",
                    market_code=market_code,
                )
                for indicator_id in MACRO_INDICATOR_IDS
            ],
            market_code=market_code,
            retrieved_at=self._now(),
            attributions=self._attributions(),
        )

    def _all_unavailable_snapshot(self, reason_code: str) -> MacroSnapshot:
        owners = self._owners()
        return MacroSnapshot(
            indicators=[],
            unavailable=[
                self._unavailable(indicator_id, owners.get(indicator_id, "unknown"), reason_code)
                for indicator_id in MACRO_INDICATOR_IDS
            ],
            market_code=self._market_code,
            retrieved_at=self._now(),
            attributions=self._attributions(),
        )

    def _owners(self) -> dict[str, str]:
        owner: dict[str, str] = {}
        for source in self._sources:
            for indicator_id in source.indicator_ids:
                owner[indicator_id] = source.source_name
        return owner

    def _attributions(self) -> list[MacroAttribution]:
        seen: list[MacroAttribution] = []
        for source in self._sources:
            attribution = SOURCE_ATTRIBUTIONS.get(source.source_name)
            if attribution is not None and attribution not in seen:
                seen.append(attribution)
        return seen

    def _unavailable(
        self,
        indicator_id: str,
        source: str,
        reason_code: str,
        *,
        market_code: str | None = None,
    ) -> MacroUnavailable:
        attribution = SOURCE_ATTRIBUTIONS.get(source)
        return MacroUnavailable(
            id=indicator_id,
            source=source,
            reason_code=reason_code if reason_code in MACRO_REASON_CODES else "source_unavailable",
            market_code=market_code or self._market_code,
            attribution=attribution.attribution if attribution else "",
            disclaimer=attribution.disclaimer if attribution else "",
        )

    def _validate_indicator(self, indicator: MacroIndicator, retrieved_at: datetime) -> str | None:
        """Return a reason code when the figure must not be shown, else None."""
        if indicator.market_code != self._market_code:
            return "invalid_observation"
        expected_unit = EXPECTED_UNITS.get(indicator.id)
        if expected_unit is not None and indicator.unit != expected_unit:
            return "invalid_observation"
        try:
            value = Decimal(indicator.value)
        except InvalidOperation:
            return "invalid_observation"
        if not value.is_finite():
            return "invalid_observation"
        bounds = self._plausible_ranges.get(indicator.id)
        if bounds is not None and not (bounds[0] <= value <= bounds[1]):
            return "implausible_value"
        retrieved_date = retrieved_at.date()
        if indicator.observed_on > retrieved_date:
            return "future_observation"
        max_age = self._freshness_days.get(indicator.id)
        if max_age is not None and indicator.observed_on < retrieved_date - timedelta(days=max_age):
            return "stale_observation"
        return None

    def _stamp(self, indicator: MacroIndicator) -> MacroIndicator:
        """Fill market + attribution metadata the adapter may have left blank."""
        attribution = SOURCE_ATTRIBUTIONS.get(indicator.source)
        updates: dict[str, object] = {}
        if not indicator.attribution and attribution is not None:
            updates["attribution"] = attribution.attribution
            updates["disclaimer"] = attribution.disclaimer
        return indicator.model_copy(update=updates) if updates else indicator

    def _fetch_all(self) -> MacroSnapshot:
        retrieved_at = self._now()
        indicators: dict[str, MacroIndicator] = {}
        unavailable: dict[str, MacroUnavailable] = {}
        owner = self._owners()
        for source in self._sources:
            if getattr(source, "market_code", self._market_code) != self._market_code:
                for indicator_id in source.indicator_ids:
                    unavailable[indicator_id] = self._unavailable(
                        indicator_id, source.source_name, "unsupported_market"
                    )
                continue
            try:
                partial = source.fetch_snapshot(retrieved_at)
            except Exception as exc:  # one source down != all down (FR-24)
                logger.warning(
                    "macro source %s unavailable (%s)",
                    source.source_name,
                    type(exc).__name__,
                )
                for indicator_id in source.indicator_ids:
                    unavailable[indicator_id] = self._unavailable(
                        indicator_id, source.source_name, "source_unavailable"
                    )
                continue
            for indicator in partial.indicators:
                if indicator.id not in source.indicator_ids:
                    continue
                reason = self._validate_indicator(indicator, retrieved_at)
                if reason is not None:
                    if indicator.id not in indicators:
                        unavailable[indicator.id] = self._unavailable(
                            indicator.id, source.source_name, reason
                        )
                    continue
                indicators[indicator.id] = self._stamp(indicator)
                unavailable.pop(indicator.id, None)
            for entry in partial.unavailable:
                if entry.id in source.indicator_ids and entry.id not in indicators:
                    unavailable[entry.id] = self._unavailable(
                        entry.id, source.source_name, entry.reason_code
                    )
        for indicator_id in MACRO_INDICATOR_IDS:
            if indicator_id not in indicators and indicator_id not in unavailable:
                unavailable[indicator_id] = self._unavailable(
                    indicator_id, owner.get(indicator_id, "unknown"), "insufficient_data"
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
            market_code=self._market_code,
            retrieved_at=retrieved_at,
            attributions=self._attributions(),
        )
