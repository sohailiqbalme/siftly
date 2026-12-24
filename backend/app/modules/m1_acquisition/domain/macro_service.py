"""Macro snapshot service: combine sources, cache in-process, fail closed.

One job: ask every MacroDataSource for its indicators, validate each figure
(future/implausible/stale observations become per-indicator unavailable
entries with stable reason codes), turn a source-level failure into
unavailable entries for exactly that source, fill any missing canonical id
as unavailable, stamp market + attribution metadata, order by the canonical
display order, and cache the snapshot. No database storage — fetch-through
with cache, per spec.

Cache behaviour (AUD-013): caching is per source, never whole-snapshot.
Each source's partial result carries its own TTL chosen by failure class
— success and permanent states (not configured, unsupported, stale,
implausible, invalid, duplicate, future, insufficient data) cache for
the long TTL, transient failures for the short negative TTL, and
rate-limit / authentication / quota states for their own configurable
TTLs — so one source's transient failure can never force refetching a
quota-limited source (BLS: 25 calls/day) every few minutes. Fetching is
single-flight (the lock is never held across a fetch; concurrent
callers wait for the in-flight result) and timestamps are stamped when
a fetch completes, not when it starts.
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
from app.modules.m1_acquisition.domain.errors import ProviderFetchError
from app.modules.m1_acquisition.domain.macro_port import SOURCE_ATTRIBUTIONS, MacroDataSource

# Reason codes whose upstream state will not change within minutes:
# refetching them on the transient TTL only burns provider quota.
_PERMANENT_REASONS = frozenset(
    {
        "not_configured",
        "unsupported_market",
        "stale_observation",
        "implausible_value",
        "invalid_observation",
        "duplicate_series",
        "future_observation",
        "insufficient_data",
    }
)
# ProviderFetchError.kind -> stable unavailable reason_code.
_ERROR_KIND_REASONS = {
    "rate_limited": "rate_limited",
    "authentication_failed": "authentication_failed",
    "quota_exhausted": "quota_exhausted",
    "not_found": "insufficient_data",
    "invalid_response": "invalid_observation",
    "oversized_response": "invalid_observation",
}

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
        permanent_cache_ttl_seconds: float | None = None,
        rate_limited_cache_ttl_seconds: float = 3600.0,
        authentication_cache_ttl_seconds: float | None = None,
        quota_cache_ttl_seconds: float = 21600.0,
        freshness_days: Mapping[str, int] | None = None,
        plausible_ranges: Mapping[str, tuple[Decimal, Decimal]] | None = None,
        clock_fn: Callable[[], float] = time.monotonic,
        now_fn: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._sources = list(sources)
        self._market_code = market_code.strip().upper()
        self._cache_ttl = max(0.0, cache_ttl_seconds)
        self._negative_cache_ttl = max(0.0, negative_cache_ttl_seconds)
        self._permanent_cache_ttl = (
            self._cache_ttl
            if permanent_cache_ttl_seconds is None
            else max(0.0, permanent_cache_ttl_seconds)
        )
        self._rate_limited_cache_ttl = max(0.0, rate_limited_cache_ttl_seconds)
        self._authentication_cache_ttl = (
            self._cache_ttl
            if authentication_cache_ttl_seconds is None
            else max(0.0, authentication_cache_ttl_seconds)
        )
        self._quota_cache_ttl = max(0.0, quota_cache_ttl_seconds)
        self._freshness_days = dict(freshness_days or {})
        self._plausible_ranges = dict(plausible_ranges or {})
        self._clock = clock_fn
        self._now = now_fn
        self._lock = threading.Lock()
        # Per-source partial cache: source_name -> (partial, cached_at, ttl).
        self._source_cache: dict[str, tuple[MacroSnapshot, float, float]] = {}
        self._assembled: MacroSnapshot | None = None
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

    def _reason_ttl(self, reason_code: str) -> float:
        """Cache TTL for one unavailable reason, by failure class."""
        if reason_code in _PERMANENT_REASONS:
            return self._permanent_cache_ttl
        if reason_code == "rate_limited":
            return self._rate_limited_cache_ttl
        if reason_code == "authentication_failed":
            return self._authentication_cache_ttl
        if reason_code == "quota_exhausted":
            return self._quota_cache_ttl
        return self._negative_cache_ttl

    def _partial_ttl(self, partial: MacroSnapshot) -> float:
        """TTL for one source partial: success is long, gaps by class."""
        if not partial.unavailable:
            return self._cache_ttl
        return min(self._reason_ttl(entry.reason_code) for entry in partial.unavailable)

    def _expired_sources(self, now: float) -> list[MacroDataSource]:
        """Sources with no cached partial or an expired one."""
        expired = []
        for source in self._sources:
            entry = self._source_cache.get(source.source_name)
            if entry is None or now - entry[1] >= entry[2]:
                expired.append(source)
        return expired

    def get_snapshot(self, market_code: str | None = None) -> MacroSnapshot:
        """Return the cached snapshot for `market_code`, refreshing expired sources.

        A market this service has no sources for fails closed per-indicator
        with ``unsupported_market`` and never fetches or relabels US data.
        Only expired sources are refetched; a quota-limited source in a
        permanent state is never refetched because another source failed.
        """
        requested = (market_code or self._market_code).strip().upper()
        if requested != self._market_code:
            return self._unsupported_market_snapshot(requested)
        while True:
            with self._lock:
                expired = self._expired_sources(self._clock())
                if not expired and self._assembled is not None:
                    return self._assembled
                if self._inflight is None:
                    event = threading.Event()
                    self._inflight = event
                    break  # this caller is the single-flight leader
                event = self._inflight
            # Follower: wait outside the lock for the leader's fetch.
            event.wait()
        try:
            self._refresh_sources(expired)
        except Exception:  # _refresh_sources is fail-closed; belt-and-braces
            logger.warning("macro snapshot fetch failed unexpectedly")
            with self._lock:
                for source in expired:
                    partial = MacroSnapshot(
                        indicators=[],
                        unavailable=[
                            self._unavailable(
                                indicator_id, source.source_name, "source_unavailable"
                            )
                            for indicator_id in source.indicator_ids
                        ],
                        market_code=self._market_code,
                        retrieved_at=self._now(),
                    )
                    self._source_cache[source.source_name] = (
                        partial,
                        self._clock(),
                        self._negative_cache_ttl,
                    )
        with self._lock:
            snapshot = self._assemble()
            self._assembled = snapshot
            self._inflight = None
            event.set()
        return snapshot

    def _refresh_sources(self, sources: list[MacroDataSource]) -> None:
        """Fetch each expired source once and cache its partial by class."""
        retrieved_at = self._now()
        for source in sources:
            if getattr(source, "market_code", self._market_code) != self._market_code:
                partial = MacroSnapshot(
                    indicators=[],
                    unavailable=[
                        self._unavailable(indicator_id, source.source_name, "unsupported_market")
                        for indicator_id in source.indicator_ids
                    ],
                    market_code=self._market_code,
                    retrieved_at=retrieved_at,
                )
            else:
                try:
                    partial = source.fetch_snapshot(retrieved_at)
                except ProviderFetchError as exc:
                    reason = _ERROR_KIND_REASONS.get(exc.kind, "source_unavailable")
                    logger.warning("macro source %s unavailable (%s)", source.source_name, exc.kind)
                    partial = MacroSnapshot(
                        indicators=[],
                        unavailable=[
                            self._unavailable(indicator_id, source.source_name, reason)
                            for indicator_id in source.indicator_ids
                        ],
                        market_code=self._market_code,
                        retrieved_at=retrieved_at,
                    )
                except Exception as exc:  # one source down != all down (FR-24)
                    logger.warning(
                        "macro source %s unavailable (%s)",
                        source.source_name,
                        type(exc).__name__,
                    )
                    partial = MacroSnapshot(
                        indicators=[],
                        unavailable=[
                            self._unavailable(
                                indicator_id, source.source_name, "source_unavailable"
                            )
                            for indicator_id in source.indicator_ids
                        ],
                        market_code=self._market_code,
                        retrieved_at=retrieved_at,
                    )
            # Validation failures (stale/implausible/invalid/future) are
            # permanent-class states of the fetched data, so the TTL is
            # chosen after validation, not from the raw partial.
            validated = self._validate_partial(source, partial, retrieved_at)
            with self._lock:
                # Stamp after the fetch completes, never at fetch start.
                self._source_cache[source.source_name] = (
                    validated,
                    self._clock(),
                    self._partial_ttl(validated),
                )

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

    def _validate_partial(
        self,
        source: MacroDataSource,
        partial: MacroSnapshot,
        retrieved_at: datetime,
    ) -> MacroSnapshot:
        """Validate one source partial; bad figures become unavailable entries."""
        indicators: dict[str, MacroIndicator] = {}
        unavailable: dict[str, MacroUnavailable] = {}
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
        for indicator_id in source.indicator_ids:
            if indicator_id not in indicators and indicator_id not in unavailable:
                unavailable[indicator_id] = self._unavailable(
                    indicator_id, source.source_name, "insufficient_data"
                )
        return MacroSnapshot(
            indicators=list(indicators.values()),
            unavailable=list(unavailable.values()),
            market_code=self._market_code,
            retrieved_at=retrieved_at,
        )

    def _assemble(self) -> MacroSnapshot:
        """Assemble the canonical snapshot from per-source cached partials."""
        indicators: dict[str, MacroIndicator] = {}
        unavailable: dict[str, MacroUnavailable] = {}
        owner = self._owners()
        retrieved_at = self._now()
        for source in self._sources:
            entry = self._source_cache.get(source.source_name)
            if entry is None:
                continue
            partial = entry[0]
            for indicator in partial.indicators:
                indicators[indicator.id] = indicator
                unavailable.pop(indicator.id, None)
            for item in partial.unavailable:
                if item.id not in indicators:
                    unavailable[item.id] = item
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
