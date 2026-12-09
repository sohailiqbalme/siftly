"""Unit tests for the M6 report repository serialisation (FR-9, FR-10)."""

import json
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest

from app.modules.m6_evidence.repository import _report_from_json, _report_to_json
from tests.unit.m6_evidence.example_inputs import (
    PERIOD_2023,
    PERIOD_2024,
    make_metric,
    make_report,
)

pytestmark = pytest.mark.unit


def _leaves(value: object) -> Iterator[object]:
    """Yield every scalar leaf of a nested JSON-safe structure."""
    if isinstance(value, dict):
        for item in value.values():
            yield from _leaves(item)
    elif isinstance(value, list):
        for item in value:
            yield from _leaves(item)
    else:
        yield value


def test_report_to_json_serialises_decimals_as_strings_in_one_pass() -> None:
    """The stored dict carries Decimals as strings and round-trips exactly."""
    report = make_report(
        metrics=[
            make_metric("MET-005", Decimal("0.123456789"), period_end=PERIOD_2023),
            make_metric("MET-005", Decimal("0.120000"), period_end=PERIOD_2024, with_trend=True),
        ]
    )
    dumped: dict[str, Any] = _report_to_json(report)
    assert '"0.123456789"' in json.dumps(dumped)
    assert all(not isinstance(leaf, Decimal) for leaf in _leaves(dumped))
    assert all(not isinstance(leaf, float) for leaf in _leaves(dumped))
    assert _report_from_json(dumped) == report
