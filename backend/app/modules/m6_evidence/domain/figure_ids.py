# m6_evidence — stable figure ids for the report and its evidence view (FR-10).

from datetime import date


def metric_figure_id(metric_id: str, period_end: date) -> str:
    """Return the figure id for one metric result row."""
    return f"metric:{metric_id}:{period_end.isoformat()}"


def finding_figure_id(rule_id: str) -> str:
    """Return the figure id for one risk finding."""
    return f"finding:{rule_id}"


def peer_figure_id(metric_id: str) -> str:
    """Return the figure id for one peer metric comparison."""
    return f"peer:{metric_id}"
