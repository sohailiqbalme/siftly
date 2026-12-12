"""Price ingest/display policy parsed from config/providers.yaml.

One job: hold the thresholds and market-session calendar that decide which
bars may be ingested (completed sessions only), how far back a first ingest
looks, how much overlap a repeat ingest re-fetches for provider
corrections, which provider wins a duplicated trade date, when the latest
bar is labelled stale, and the per-IP rate limits for the ingest/macro
endpoints. Values come from config; the fallbacks here only apply when
config is missing/malformed and are deliberately conservative.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import load_domain_config

DEFAULT_PROVIDER_PRECEDENCE: tuple[str, ...] = ("twelve_data", "massive")


@dataclass(frozen=True)
class MarketCalendar:
    """Session close + provider delay for one market (completed bars only)."""

    timezone: str
    session_close: time
    provider_delay_minutes: int
    trading_weekdays: tuple[int, ...]


@dataclass(frozen=True)
class RateLimitPolicy:
    """Per-IP sliding-window limit for one endpoint."""

    max_requests: int
    window_seconds: float


@dataclass(frozen=True)
class PricePolicy:
    """All price thresholds/calendar data ingest and display need."""

    history_years: int = 5
    correction_overlap_days: int = 7
    latest_stale_after_days: int = 7
    metric_max_close_age_days: int = 45
    provider_precedence: tuple[str, ...] = DEFAULT_PROVIDER_PRECEDENCE
    markets: Mapping[str, MarketCalendar] = field(default_factory=dict)
    ingest_rate_limit: RateLimitPolicy = RateLimitPolicy(10, 60.0)
    macro_rate_limit: RateLimitPolicy = RateLimitPolicy(60, 60.0)

    def latest_completed_session(self, market_code: str, now: datetime) -> date:
        """Most recent trade date whose session has closed (+ provider delay).

        A market with no configured calendar fails closed to the day before
        the current UTC date, so an in-progress session bar is never taken
        as final. Exchange holidays need no entry: no bar exists that day,
        and the previous trading day is still a completed session.
        """
        now_utc = now.astimezone(UTC) if now.tzinfo else now.replace(tzinfo=UTC)
        calendar = self.markets.get(market_code.strip().upper())
        if calendar is None:
            return now_utc.date() - timedelta(days=1)
        try:
            zone = ZoneInfo(calendar.timezone)
        except (ZoneInfoNotFoundError, ValueError):
            return now_utc.date() - timedelta(days=1)
        local_now = now_utc.astimezone(zone)
        candidate = local_now.date()
        close_at = datetime.combine(candidate, calendar.session_close, tzinfo=zone) + timedelta(
            minutes=calendar.provider_delay_minutes
        )
        if local_now < close_at:
            candidate -= timedelta(days=1)
        while candidate.weekday() not in calendar.trading_weekdays:
            candidate -= timedelta(days=1)
        return candidate

    def provider_rank(self, provider: str) -> int:
        """Precedence rank (lower wins); unlisted providers rank last."""
        try:
            return self.provider_precedence.index(provider)
        except ValueError:
            return len(self.provider_precedence)


def _mapping(value: object) -> Mapping[str, object]:
    return value if isinstance(value, Mapping) else {}


def _bounded_int(value: object, default: int, *, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value if minimum <= value <= maximum else default


def _rate_limit(value: object, default: RateLimitPolicy) -> RateLimitPolicy:
    cfg = _mapping(value)
    max_requests = _bounded_int(
        cfg.get("max_requests"), default.max_requests, minimum=1, maximum=100000
    )
    window = cfg.get("window_seconds")
    window_seconds = (
        float(window)
        if isinstance(window, (int, float))
        and not isinstance(window, bool)
        and 1 <= window <= 86400
        else default.window_seconds
    )
    return RateLimitPolicy(max_requests=max_requests, window_seconds=window_seconds)


def _market_calendar(value: object) -> MarketCalendar | None:
    cfg = _mapping(value)
    timezone = cfg.get("timezone")
    close_raw = cfg.get("session_close")
    delay = _bounded_int(cfg.get("provider_delay_minutes"), -1, minimum=0, maximum=1440)
    weekdays_raw = cfg.get("trading_weekdays")
    if not isinstance(timezone, str) or not timezone.strip() or delay < 0:
        return None
    if not isinstance(close_raw, str):
        return None
    try:
        session_close = time.fromisoformat(close_raw.strip())
    except ValueError:
        return None
    if not isinstance(weekdays_raw, list) or not weekdays_raw:
        return None
    weekdays = tuple(
        day
        for day in weekdays_raw
        if isinstance(day, int) and not isinstance(day, bool) and 0 <= day <= 6
    )
    if len(weekdays) != len(weekdays_raw):
        return None
    return MarketCalendar(
        timezone=timezone.strip(),
        session_close=session_close,
        provider_delay_minutes=delay,
        trading_weekdays=weekdays,
    )


def price_policy_from_config(config: Mapping[str, object] | None) -> PricePolicy:
    """Parse PricePolicy from a providers.yaml mapping (conservative defaults)."""
    defaults = PricePolicy()
    if config is None:
        return defaults
    price_cfg = _mapping(config.get("price"))
    macro_cfg = _mapping(config.get("macro"))
    precedence_raw = price_cfg.get("provider_precedence")
    precedence = (
        tuple(item.strip() for item in precedence_raw if isinstance(item, str) and item.strip())
        if isinstance(precedence_raw, list)
        else ()
    )
    markets: dict[str, MarketCalendar] = {}
    for code, raw_calendar in _mapping(price_cfg.get("markets")).items():
        calendar = _market_calendar(raw_calendar)
        if calendar is not None:
            markets[str(code).strip().upper()] = calendar
    return PricePolicy(
        history_years=_bounded_int(
            price_cfg.get("history_years"), defaults.history_years, minimum=1, maximum=50
        ),
        correction_overlap_days=_bounded_int(
            price_cfg.get("correction_overlap_days"),
            defaults.correction_overlap_days,
            minimum=0,
            maximum=365,
        ),
        latest_stale_after_days=_bounded_int(
            price_cfg.get("latest_stale_after_days"),
            defaults.latest_stale_after_days,
            minimum=1,
            maximum=365,
        ),
        metric_max_close_age_days=_bounded_int(
            price_cfg.get("metric_max_close_age_days"),
            defaults.metric_max_close_age_days,
            minimum=1,
            maximum=3650,
        ),
        provider_precedence=precedence or defaults.provider_precedence,
        markets=markets,
        ingest_rate_limit=_rate_limit(
            price_cfg.get("ingest_rate_limit"), defaults.ingest_rate_limit
        ),
        macro_rate_limit=_rate_limit(macro_cfg.get("rate_limit"), defaults.macro_rate_limit),
    )


def load_price_policy() -> PricePolicy:
    """Load PricePolicy from config/providers.yaml; malformed config = defaults."""
    try:
        config = load_domain_config("providers.yaml")
    except (FileNotFoundError, ValueError):
        return PricePolicy()
    return price_policy_from_config(config)
