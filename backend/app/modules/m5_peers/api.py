# m5_peers — public Python facade. Other modules import only this file.

from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.contracts.canonical import Company, PriceBar
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison
from app.core.config import load_domain_config
from app.modules.m2_validation.api import (
    ValidationDomainError,
    get_company,
    list_valid_price_bars,
    list_valid_statements,
    load_company_bundle,
)
from app.modules.m3_analysis.api import AnalysisDomainError, calculate_metrics
from app.modules.m5_peers import repository
from app.modules.m5_peers.domain.comparison import compare_all_metrics
from app.modules.m5_peers.domain.errors import PeerDomainError
from app.modules.m5_peers.domain.inputs import PeerMetricInput, PeerMetricInputs
from app.modules.m5_peers.domain.peers_config import load_peer_policy


def _max_price_age_days() -> int | None:
    """Quote freshness limit from config/providers.yaml, or None if unreadable."""
    try:
        providers = load_domain_config("providers.yaml")
    except Exception:
        return None
    price_cfg = providers.get("price") if isinstance(providers, dict) else None
    value = price_cfg.get("metric_max_close_age_days") if isinstance(price_cfg, dict) else None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _validate_peer_list(target_company_id: str, peer_company_ids: list[str]) -> None:
    """Check the requested peer list before any metric is loaded (FR-7)."""
    if target_company_id in peer_company_ids:
        raise PeerDomainError("validation_error", 422)
    if len(set(peer_company_ids)) != len(peer_company_ids):
        raise PeerDomainError("validation_error", 422)


def _load_company(db: Session, company_id: str) -> Company:
    """Return the canonical Company for `company_id` or raise 404."""
    try:
        return get_company(db, company_id)
    except ValidationDomainError as exc:
        raise PeerDomainError(exc.code, exc.status_code) from exc


def _load_validated_inputs(
    db: Session, company_id: str
) -> tuple[Company, list[MetricResult], list[PriceBar], date]:
    """Load a company's validated statements, metrics and price bars.

    Returns the company, its metric results, its valid price bars, and its
    latest statement period end. A company with no validated statements has
    no period to compare at and raises `insufficient_data`. The bundle is
    loaded once and shared between the statement, price-bar, and metric
    reads instead of once per read.
    """
    company = _load_company(db, company_id)
    try:
        bundle = load_company_bundle(db, company_id)
        statements = list_valid_statements(db, company_id, bundle=bundle)
        price_bars = list_valid_price_bars(db, company_id, bundle=bundle)
        results = calculate_metrics(db, company_id, bundle=bundle)
    except (ValidationDomainError, AnalysisDomainError) as exc:
        raise PeerDomainError(exc.code, exc.status_code) from exc
    if not statements:
        raise PeerDomainError("insufficient_data", 422)
    if not results:
        raise PeerDomainError("insufficient_data", 422)
    return company, results, price_bars, statements[-1].period_end


def _ticker_for(db: Session, company: Company) -> str:
    """Return the company's instrument ticker, or its id when none is stored."""
    ticker = repository.get_ticker(db, company.company_id)
    if ticker is not None:
        return ticker
    return company.external_ids.get("ticker", company.company_id)


def _latest_price_date(price_bars: list[PriceBar], period_end: date) -> date | None:
    """Latest valid price-bar trade date on or before `period_end`, if any."""
    latest: date | None = None
    for bar in price_bars:
        if bar.trade_date <= period_end:
            if latest is None or bar.trade_date > latest:
                latest = bar.trade_date
    return latest


@dataclass
class _PeerResultsIndex:
    """One peer's metric results indexed once by (metric_id, period_end).

    `by_metric` maps each metric to its results by period end (first result
    wins on a duplicate period); `latest` maps each metric to its latest
    result overall, so matching is an O(1) lookup instead of a full scan
    per metric.
    """

    by_metric: dict[str, dict[date, MetricResult]]
    latest: dict[str, MetricResult]


def _index_peer_results(results: list[MetricResult]) -> _PeerResultsIndex:
    """Index peer results once by (metric_id, period_end) plus latest per metric."""
    by_metric: dict[str, dict[date, MetricResult]] = {}
    latest: dict[str, MetricResult] = {}
    for result in results:
        by_metric.setdefault(result.metric_id, {}).setdefault(result.period_end, result)
        current = latest.get(result.metric_id)
        if current is None or result.period_end > current.period_end:
            latest[result.metric_id] = result
    return _PeerResultsIndex(by_metric=by_metric, latest=latest)


def _matched_result(
    index: _PeerResultsIndex, metric_id: str, target_period_end: date
) -> MetricResult | None:
    """Match one metric to the target period, else the latest available period.

    Previous-available reading (spec M5-07, D21): a gap does not break the
    match, and the period difference is flagged on the comparison. A peer
    with no result for the metric returns None and is excluded with a
    reason instead of aborting the comparison (AUD-022).
    """
    by_period = index.by_metric.get(metric_id)
    if by_period is None:
        return None
    exact = by_period.get(target_period_end)
    if exact is not None:
        return exact
    return index.latest[metric_id]


def suggest_peers(db: Session, company_id: str) -> list[Company]:
    """Suggest peers from the target company's stored sector (FR-7).

    An Unknown-sector target gets no suggestions: Unknown companies are
    never matched to each other as if they shared a sector (AUD-006).
    """
    company = _load_company(db, company_id)
    if company.sector.strip().lower() in ("", "unknown"):
        return []
    return repository.list_sector_companies(db, company.sector, exclude_company_id=company_id)


def compare_peers(
    db: Session, target_company_id: str, peer_company_ids: list[str]
) -> PeerComparison:
    """Compare the target with the supplied peers on the M3 metric set (FR-8)."""
    _validate_peer_list(target_company_id, peer_company_ids)
    target, target_results, target_bars, target_period_end = _load_validated_inputs(
        db, target_company_id
    )
    # One peer with no usable data is excluded per metric with a reason;
    # it never aborts the whole comparison (AUD-022). An unknown peer id
    # is still a request error (404 from _load_company).
    peers: list[tuple[Company, str, _PeerResultsIndex | None, list[PriceBar], str]] = []
    for peer_id in peer_company_ids:
        peer_company = _load_company(db, peer_id)
        try:
            peer, peer_results, peer_bars, _peer_period_end = _load_validated_inputs(db, peer_id)
            peers.append(
                (peer, _ticker_for(db, peer), _index_peer_results(peer_results), peer_bars, "")
            )
        except PeerDomainError as exc:
            if exc.code != "insufficient_data":
                raise
            peers.append(
                (
                    peer_company,
                    _ticker_for(db, peer_company),
                    None,
                    [],
                    "peer has no validated statements or metric results",
                )
            )
    target_period_results = [
        result for result in target_results if result.period_end == target_period_end
    ]
    metric_ids = sorted({result.metric_id for result in target_period_results})
    if not metric_ids:
        raise PeerDomainError("insufficient_data", 422)
    metric_names = {result.metric_id: result.name for result in target_period_results}
    target_price_date = _latest_price_date(target_bars, target_period_end)
    metric_inputs: list[PeerMetricInputs] = []
    for metric_id in metric_ids:
        target_result = next(
            (result for result in target_period_results if result.metric_id == metric_id),
            None,
        )
        peer_inputs: list[PeerMetricInput] = []
        for peer, ticker, peer_index, peer_bars, unavailable_reason in peers:
            matched = (
                _matched_result(peer_index, metric_id, target_period_end)
                if peer_index is not None
                else None
            )
            peer_inputs.append(
                PeerMetricInput(
                    company=peer,
                    ticker=ticker,
                    result=matched,
                    price_date=(
                        _latest_price_date(peer_bars, matched.period_end)
                        if matched is not None
                        else None
                    ),
                    unavailable_reason=unavailable_reason
                    or (f"peer has no {metric_id} result" if matched is None else ""),
                )
            )
        metric_inputs.append(
            PeerMetricInputs(
                metric_id=metric_id,
                name=metric_names[metric_id],
                target_company=target,
                target_result=target_result,
                target_price_date=target_price_date,
                peers=tuple(peer_inputs),
                max_price_age_days=_max_price_age_days(),
                require_known_sector=load_peer_policy().require_known_sector,
            )
        )
    comparisons = compare_all_metrics(tuple(metric_inputs))
    return PeerComparison(
        comparison_id=str(uuid4()),
        target_company_id=target_company_id,
        peer_company_ids=list(peer_company_ids),
        comparisons=comparisons,
        created_at=datetime.now(UTC),
    )


def compare_and_persist_peers(
    db: Session, target_company_id: str, peer_company_ids: list[str]
) -> tuple[str, PeerComparison]:
    """Compare the target with its peers and persist the run (new snapshot)."""
    comparison = compare_peers(db, target_company_id, peer_company_ids)
    snapshot_id = repository.save_comparison(db, comparison)
    return snapshot_id, comparison


def list_latest_comparison(
    db: Session,
    company_id: str,
    *,
    company: Company | None = None,
) -> PeerComparison:
    """Return the latest persisted peer comparison for `company_id` or raise 404.

    Pass a company already verified by the caller to skip the repeat
    existence check; when omitted the company is looked up here.
    """
    if company is None:
        _load_company(db, company_id)
    elif company.company_id != company_id:
        raise PeerDomainError("not_found", 404)
    comparison = repository.list_latest_comparison(db, company_id)
    if comparison is None:
        raise PeerDomainError("not_found", 404)
    return comparison


__all__ = [
    "PeerDomainError",
    "compare_and_persist_peers",
    "compare_peers",
    "list_latest_comparison",
    "suggest_peers",
]
