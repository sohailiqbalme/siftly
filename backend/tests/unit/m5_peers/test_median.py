# m5_peers — unit tests for the peer median and range (FR-8).

from decimal import Decimal

import pytest

from app.modules.m5_peers.domain.median import peer_median, peer_range

pytestmark = pytest.mark.unit


def test_median_of_odd_count_is_the_middle_value() -> None:
    """Three peer values: the median is the middle one."""
    assert peer_median([Decimal("1"), Decimal("3"), Decimal("2")]) == Decimal("2")


def test_median_of_even_count_is_the_mean_of_the_two_middle_values() -> None:
    """Four peer values: the median is the mean of the two middle values."""
    assert peer_median([Decimal("1"), Decimal("2"), Decimal("3"), Decimal("4")]) == Decimal("2.5")


def test_median_of_one_value_is_that_value() -> None:
    """One peer value: the median is the value itself."""
    assert peer_median([Decimal("7")]) == Decimal("7")


def test_median_of_two_values_is_their_mean() -> None:
    """Two peer values: the median is their mean (too few peers is a separate check)."""
    assert peer_median([Decimal("1"), Decimal("3")]) == Decimal("2")


def test_median_sorts_unsorted_values() -> None:
    """Unsorted peer values give the same median as sorted ones."""
    assert peer_median([Decimal("9"), Decimal("1"), Decimal("5")]) == Decimal("5")


def test_median_of_no_values_raises() -> None:
    """No peer values: the median cannot be computed."""
    with pytest.raises(ValueError, match="at least one value"):
        peer_median([])


def test_range_is_minimum_and_maximum() -> None:
    """The peer range is the minimum and maximum peer values."""
    assert peer_range([Decimal("3"), Decimal("1"), Decimal("2")]) == (
        Decimal("1"),
        Decimal("3"),
    )


def test_range_of_no_values_raises() -> None:
    """No peer values: the range cannot be computed."""
    with pytest.raises(ValueError, match="at least one value"):
        peer_range([])
