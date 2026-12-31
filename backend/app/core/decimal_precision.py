"""Explicit Decimal storage precision handling (RM-04, AUD-025, AUD-048i).

Single rounding convention for the whole backend: ROUND_HALF_UP
(``ROUNDING_MODE`` below). Every quantize / integral rounding site
passes it explicitly — never the Decimal context default
(ROUND_HALF_EVEN), which would round exact halves differently in
different modules.

Postgres ``Numeric(p, s)`` silently rounds a value with more than ``s``
fractional digits and errors only on integer overflow; SQLite may store
a binary approximation. Neither may silently change a figure that
evidence claims is exact.

Computed metric/peer figures therefore use one documented storage
scale (12 fractional digits, ``Numeric(38,12)``): the producing module
quantizes deterministically with ROUND_HALF_UP before building the
result and its Evidence, so the displayed value, evidence result and
stored value are the same figure. Persistence then validates exact fit
and fails closed for any direct caller that bypasses that step.
"""

from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import cast

# AUD-048i: the one rounding mode; import this, never a bare
# quantize() that inherits the context's ROUND_HALF_EVEN.
ROUNDING_MODE = ROUND_HALF_UP

METRIC_STORAGE_SCALE = 12
METRIC_STORAGE_PRECISION = 38


def quantize_decimal(value: Decimal, *, scale: int = METRIC_STORAGE_SCALE) -> Decimal:
    """Quantize ``value`` to ``scale`` fractional digits, ROUND_HALF_UP.

    The local context is widened so large monetary values do not fail
    merely because the default Decimal context holds 28 significant
    digits; integer-capacity overflow is still rejected by
    :func:`validate_decimal_fits` at persistence time.
    """
    if not value.is_finite():
        raise ValueError("value must be a finite Decimal")
    quantum = Decimal(1).scaleb(-scale)
    integer_digits = max(1, value.adjusted() + 1) if value else 1
    with localcontext() as context:
        context.prec = max(80, integer_digits + scale + 2)
        quantized = value.quantize(quantum, rounding=ROUNDING_MODE)
    return normalize_decimal(quantized)


def normalize_decimal(value: Decimal) -> Decimal:
    """Drop insignificant trailing zeros without exponent notation.

    Database Numeric(38,12) reads return 0.120000000000; the displayed
    figure is the same value as 0.12 and should not gain fake precision.
    """
    if not value.is_finite():
        raise ValueError("value must be a finite Decimal")
    return Decimal(format(value.normalize(), "f"))


def validate_decimal_fits(value: Decimal, *, precision: int, scale: int, field: str) -> None:
    """Raise ValueError unless ``value`` fits Numeric(precision, scale) exactly."""
    if not value.is_finite():
        raise ValueError(f"{field} must be a finite Decimal")
    sign, digits, raw_exponent = value.as_tuple()
    del sign
    exponent = cast(int, raw_exponent)  # finite check above excludes n/N/F
    fractional_digits = max(0, -exponent)
    # Trailing zeros beyond the scale are exact, not lossy.
    trimmed = list(digits)
    while fractional_digits > scale and trimmed and trimmed[-1] == 0:
        trimmed.pop()
        fractional_digits -= 1
    if fractional_digits > scale:
        raise ValueError(
            f"{field}={value} has more than {scale} fractional digits; "
            "storing it would silently round the figure"
        )
    integer_digits = max(0, len(digits) + exponent)
    if integer_digits > precision - scale:
        raise ValueError(f"{field}={value} exceeds Numeric({precision},{scale}) integer capacity")
