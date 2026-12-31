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
    """One peer company with its matched metric result and market-data date.

    ``result`` is None when the peer has no usable data at all: the peer
    is excluded with ``unavailable_reason`` instead of aborting the
    whole comparison (AUD-022).
    """

    company: Company
    ticker: str
    result: MetricResult | None
    price_date: date | None
    unavailable_reason: str = ""
    # Statement identity for the matched period (Phase 05): currency
    # for the dimensionless-vs-monetary reading, and the restatement
    # version (version > 1 or an amendment form = restated reading).
    currency: str = ""
    statement_version: int | None = None
    restated: bool = False


@dataclass(frozen=True)
class PeerMetricInputs:
    """Everything one metric comparison needs, already validated (FR-8)."""

    metric_id: str
    name: str
    target_company: Company
    target_result: MetricResult | None
    target_price_date: date | None
    peers: tuple[PeerMetricInput, ...]
    # Price-metric quote freshness limit from config/providers.yaml
    # (metric_max_close_age_days); None disables the age check only
    # when the caller could not read config — never a guessed number.
    max_price_age_days: int | None = None
    require_known_sector: bool = True
    separate_financial_sector: bool = True
    target_currency: str = ""
    # Selection provenance recorded in Evidence so a persisted snapshot
    # can be read back with its cohort reasons intact.
    selection_mode: str = "unknown"
    cohort_json: str = ""
