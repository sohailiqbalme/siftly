# m5_peers — peer median and range over Decimal values (FR-8).
"""Median is the middle value (odd count) or the mean of the two middle
values (even count). Range is the minimum and maximum. Decimal throughout,
never float. No ranking: values are only summarised, never ordered by
company."""

from collections.abc import Sequence
from decimal import Decimal


def peer_median(values: Sequence[Decimal]) -> Decimal:
    """Return the median of `values` (mean of the two middle values when even)."""
    if not values:
        raise ValueError("peer median needs at least one value")
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / Decimal(2)


def peer_range(values: Sequence[Decimal]) -> tuple[Decimal, Decimal]:
    """Return the (minimum, maximum) peer range of `values`."""
    if not values:
        raise ValueError("peer range needs at least one value")
    return min(values), max(values)
