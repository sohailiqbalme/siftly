"""Safe parsing helpers for untrusted provider payloads.

One job: turn provider JSON values into typed Python values (Decimal, int,
date, dict, list) or raise ProviderFetchError with a safe message. JSON
numbers are decoded with parse_float=Decimal so prices never pass through a
binary float.
"""

import json
from datetime import date
from decimal import Decimal, InvalidOperation

import httpx

from app.core.decimal_precision import ROUNDING_MODE
from app.modules.m1_acquisition.domain.errors import ProviderFetchError


def parse_json_object(provider: str, response: httpx.Response) -> dict[str, object]:
    """Decode a JSON object response body, Decimal-safe, or fail closed."""
    payload: object = None
    try:
        payload = json.loads(response.content, parse_float=Decimal)
    except (ValueError, UnicodeDecodeError):
        payload = None
    if payload is None:
        raise ProviderFetchError(provider, "response was not valid JSON", kind="invalid_response")
    if not isinstance(payload, dict):
        raise ProviderFetchError(
            provider, "response was not a JSON object", kind="invalid_response"
        )
    return {str(key): value for key, value in payload.items()}


def http_status_kind(status_code: int) -> str:
    """Failure class for an HTTP status (RM-05 cache/quota policy)."""
    if status_code == 429:
        return "rate_limited"
    if status_code in (401, 403):
        return "authentication_failed"
    if status_code == 404:
        return "not_found"
    return "transient"


def require_ok_status(provider: str, response: httpx.Response) -> None:
    """Raise a safe ProviderFetchError for HTTP error statuses."""
    if response.status_code >= 400:
        raise ProviderFetchError(
            provider,
            f"request failed (HTTP {response.status_code})",
            kind=http_status_kind(response.status_code),
        )


def as_dict(value: object) -> dict[str, object] | None:
    """Return value as a str-keyed dict, or None when it is not an object."""
    if not isinstance(value, dict):
        return None
    return {str(key): item for key, item in value.items()}


def as_list(value: object) -> list[object] | None:
    """Return value as a list, or None when it is not a JSON array."""
    if not isinstance(value, list):
        return None
    return list(value)


def parse_decimal(provider: str, value: object, field: str) -> Decimal:
    """Parse a Decimal from a provider string/number; reject floats and junk."""
    if isinstance(value, bool) or value is None:
        raise ProviderFetchError(provider, f"missing or invalid {field} value")
    parsed: Decimal | None
    if isinstance(value, Decimal):
        parsed = value
    elif isinstance(value, int):
        parsed = Decimal(value)
    elif isinstance(value, str):
        cleaned = value.strip().replace(",", "")
        if not cleaned:
            raise ProviderFetchError(provider, f"missing or invalid {field} value")
        try:
            parsed = Decimal(cleaned)
        except InvalidOperation:
            parsed = None
        if parsed is None:
            raise ProviderFetchError(provider, f"missing or invalid {field} value")
    else:
        # A float here means the payload bypassed Decimal-safe decoding.
        raise ProviderFetchError(provider, f"missing or invalid {field} value")
    if not parsed.is_finite():
        raise ProviderFetchError(provider, f"missing or invalid {field} value")
    return parsed


def parse_volume(provider: str, value: object) -> int:
    """Parse a non-negative share volume (AUD-048h).

    Missing/empty volume is explicit, never silently 0: an absent
    volume is not evidence that no shares traded, so it fails closed
    like every other missing price-bar field. A reported 0 stays 0.
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ProviderFetchError(provider, "missing or invalid volume value")
    parsed = parse_decimal(provider, value, "volume")
    if parsed < 0:
        raise ProviderFetchError(provider, "negative volume value")
    return int(parsed.to_integral_value(rounding=ROUNDING_MODE))


def parse_iso_date(provider: str, value: object, field: str) -> date:
    """Parse a YYYY-MM-DD date (a trailing time part is ignored)."""
    if not isinstance(value, str) or len(value.strip()) < 10:
        raise ProviderFetchError(provider, f"missing or invalid {field} value")
    parsed_date: date | None = None
    try:
        parsed_date = date.fromisoformat(value.strip()[:10])
    except ValueError:
        parsed_date = None
    if parsed_date is None:
        raise ProviderFetchError(provider, f"missing or invalid {field} value")
    return parsed_date


def format_decimal(value: Decimal) -> str:
    """Format a Decimal plainly, keeping at least one decimal place.

    Macro percentages read honestly as "4.0", not "4"; needless trailing
    zeros beyond that are dropped ("4.100" -> "4.1", "0.140" -> "0.14").
    """
    normalized = value.normalize()
    # normalize() can produce exponent form (e.g. 1E+2); format 'f' pins plain.
    text = format(normalized, "f")
    return text if "." in text else f"{text}.0"
