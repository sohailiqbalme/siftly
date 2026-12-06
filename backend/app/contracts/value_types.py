"""Shared strict value types for contracts: Decimal-only money/ratios and UTC-aware datetimes."""

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated

from pydantic import AfterValidator, BeforeValidator, ConfigDict, ValidationInfo

STRICT_FROZEN_CONFIG = ConfigDict(strict=True, frozen=True)


def _parse_strict_decimal(value: object, info: ValidationInfo) -> object:
    """Reject Python/JSON floats; parse Decimal strings in JSON mode only."""
    if isinstance(value, float):
        raise ValueError("float is forbidden for monetary/ratio fields; use Decimal")
    if info.mode == "json" and isinstance(value, str):
        try:
            return Decimal(value)
        except InvalidOperation as exc:
            raise ValueError("Invalid decimal value in JSON") from exc
    return value


def _require_utc_datetime(value: datetime) -> datetime:
    """Reject naive datetimes and normalize timezone-aware datetimes to UTC."""
    if value.tzinfo is None:
        raise ValueError("Naive datetime is forbidden; provide timezone-aware UTC datetime")
    return value.astimezone(UTC)


StrictDecimal = Annotated[Decimal, BeforeValidator(_parse_strict_decimal)]
UtcDatetime = Annotated[datetime, AfterValidator(_require_utc_datetime)]
