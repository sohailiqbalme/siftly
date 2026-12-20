# m3_analysis — unit tests for the metric registry (FR-21.6, FR-4).

import pytest

from app.modules.m3_analysis.domain import registry
from app.modules.m3_analysis.domain.registry import metric_definitions

pytestmark = pytest.mark.unit


def test_registry_has_all_26_catalogue_metrics() -> None:
    """The registry covers MET-001 to MET-026, one function each, no duplicates."""
    definitions = metric_definitions()
    assert len(definitions) == 26
    ids = [d.metric_id for d in definitions]
    assert ids == [f"MET-{n:03d}" for n in range(1, 27)]
    assert len({d.name for d in definitions}) == 26
    assert all(d.unit in {"ratio", "x", "currency", "points"} for d in definitions)
    assert all(d.formula for d in definitions)


def test_registry_excludes_financials_only_for_altman() -> None:
    """Only Altman Z-Score (MET-025) excludes the Financials sector."""
    definitions = {d.metric_id: d for d in metric_definitions()}
    assert definitions["MET-025"].exclude_sectors == ("Financials",)
    for metric_id, definition in definitions.items():
        if metric_id != "MET-025":
            assert definition.exclude_sectors == ()


def test_registry_definitions_are_cached_once_per_process() -> None:
    """Repeated calls return the same built definitions, not a rebuild."""
    assert metric_definitions() is metric_definitions()


def test_registry_rejects_unit_with_no_config_entry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A unit for a metric id missing from metrics.yaml fails loudly at load."""
    monkeypatch.setitem(registry.METRIC_UNITS, "MET-999", "ratio")
    metric_definitions.cache_clear()
    try:
        with pytest.raises(ValueError, match="no metrics.yaml entry"):
            metric_definitions()
    finally:
        metric_definitions.cache_clear()


def test_registry_rejects_formula_text_with_no_config_entry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Formula text for a metric id missing from metrics.yaml fails loudly."""
    monkeypatch.setitem(registry.FORMULA_TEXT, "MET-999", "made-up formula")
    metric_definitions.cache_clear()
    try:
        with pytest.raises(ValueError, match="no metrics.yaml entry"):
            metric_definitions()
    finally:
        metric_definitions.cache_clear()
