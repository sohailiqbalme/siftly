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


def _parse_utc_datetime(value: object, info: ValidationInfo) -> object:
    """Parse ISO datetime strings (FastAPI validates bodies in python mode,
    so JSON strings arrive here too). The naive-datetime rejection still
    applies: the AfterValidator runs afterwards on the parsed value.
    """
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Invalid datetime value in JSON") from exc
    return value


StrictDecimal = Annotated[Decimal, BeforeValidator(_parse_strict_decimal)]
UtcDatetime = Annotated[
    datetime,
    BeforeValidator(_parse_utc_datetime),
    AfterValidator(_require_utc_datetime),
]
