# m5_peers — the validated inputs one peer comparison may read (FR-7, FR-8).
"""One frozen bundle per metric: the target company and its result at the
target period, plus each peer company with its matched result (same period
where available, otherwise its latest available period) and its market-data
date. The comparison reads only this bundle — it never touches the database
and never calculates a metric. Every peer carries a matched result: a peer
with no metric result at all is refused by the API before the bundle is
built (`insufficient_data`), so the domain never has to invent a period."""

from dataclasses import dataclass
from datetime import date

from app.contracts.canonical import Company
from app.contracts.metrics import MetricResult


@dataclass(frozen=True)
class PeerMetricInput:
    """One peer company with its matched metric result and market-data date."""

    company: Company
    ticker: str
    result: MetricResult
    price_date: date | None


@dataclass(frozen=True)
class PeerMetricInputs:
    """Everything one metric comparison needs, already validated (FR-8)."""

    metric_id: str
    name: str
    target_company: Company
    target_result: MetricResult | None
    target_price_date: date | None
    peers: tuple[PeerMetricInput, ...]
