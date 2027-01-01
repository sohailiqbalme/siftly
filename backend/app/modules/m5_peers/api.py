# m5_peers — public Python facade. Other modules import only this file.

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy.orm import Session

from app.contracts.canonical import Company, FinancialStatement, PriceBar
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison, PeerSuggestion, ProfessionalComparison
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
from app.modules.m5_peers.domain.cohort import (
    CandidateFacts,
    manual_cohort,
    select_automatic_cohort,
)
from app.modules.m5_peers.domain.comparison import compare_all_metrics
from app.modules.m5_peers.domain.errors import PeerDomainError
from app.modules.m5_peers.domain.inputs import PeerMetricInput, PeerMetricInputs
from app.modules.m5_peers.domain.peers_config import load_peer_policy
from app.modules.m5_peers.domain.professional import METRIC_GROUPS, common_size, metric_trends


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
) -> tuple[Company, list[MetricResult], list[PriceBar], date, list[FinancialStatement]]:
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
    return company, results, price_bars, statements[-1].period_end, list(statements)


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
    """One peer's metric results grouped by metric id.

    A peer can hold an annual and a quarterly result for the same
    metric (even the same period end), so matching must choose by
    period type, never by whichever row was indexed first or ends
    latest overall.
    """

    by_metric: dict[str, list[MetricResult]]


def _index_peer_results(results: list[MetricResult]) -> _PeerResultsIndex:
    """Group peer results by metric id for period-aware matching."""
    by_metric: dict[str, list[MetricResult]] = {}
    for result in results:
        by_metric.setdefault(result.metric_id, []).append(result)
    return _PeerResultsIndex(by_metric=by_metric)


def _matched_result(
    index: _PeerResultsIndex,
    metric_id: str,
    target_period_end: date,
    target_period_type: str = "annual",
) -> MetricResult | None:
    """Match one metric to the target's period type and period.

    Same period type first: the exact period end when the peer has
    it, else the peer's latest result of that type (previous-
    available reading, spec M5-07/D21; the period difference is
    flagged on the comparison). A later quarter therefore never
    displaces the annual peer figure in an annual comparison, and
    vice versa. Only when the peer has no result of the target's
    type at all is its latest other-type result returned, so the
    comparison excludes it with the period-type reason named. A
    peer with no result for the metric returns None and is excluded
    with a reason instead of aborting the comparison (AUD-022).
    Legacy results with no recorded period type stay eligible for
    either type: their type cannot be disproved.
    """
    candidates = index.by_metric.get(metric_id)
    if not candidates:
        return None
    same_type = [
        result for result in candidates if result.period_type in (None, target_period_type)
    ]
    pool = same_type or candidates
    exact = [result for result in pool if result.period_end == target_period_end]
    if exact:
        typed = [result for result in exact if result.period_type == target_period_type]
        return (typed or exact)[0]
    latest_end = max(result.period_end for result in pool)
    at_latest = [result for result in pool if result.period_end == latest_end]
    typed = [result for result in at_latest if result.period_type == target_period_type]
    return (typed or at_latest)[0]


def _target_statement(
    statements: list[FinancialStatement], period_type: str | None
) -> FinancialStatement | None:
    """The statement a peer comparison is anchored on.

    An explicit annual/quarterly request anchors on the latest
    statement of that type only. Unspecified prefers the latest
    annual statement whenever one exists — a later quarterly slice
    must not collapse an annual peer comparison into a quarterly
    target no annual peer can match — and falls back to the latest
    statement for a company with only quarterly data.
    """
    if period_type is not None:
        pool = [s for s in statements if s.period_type == period_type]
    else:
        pool = [s for s in statements if s.period_type == "annual"] or list(statements)
    if not pool:
        return None
    return max(pool, key=lambda s: (s.period_end, s.filed_at))


def suggest_peers(db: Session, company_id: str) -> list[Company]:
    """Suggest peers from the target company's stored sector (FR-7).

    An Unknown-sector target gets no suggestions: Unknown companies are
    never matched to each other as if they shared a sector (AUD-006).
    """
    company = _load_company(db, company_id)
    if company.sector.strip().lower() in ("", "unknown"):
        return []
    return repository.list_sector_companies(db, company.sector, exclude_company_id=company_id)


def _accounting_basis(statements: list[FinancialStatement]) -> str:
    """Basis of the latest statement from recorded source concepts.

    "" when no concept was recorded; "mixed" when the latest statement
    carries both US GAAP and IFRS concepts (basis not proven single).
    Older statements never override the latest basis.
    """
    if not statements:
        return ""
    latest = max(statements, key=lambda s: (s.period_end, s.filed_at))
    bases = set()
    for concept in latest.item_sources.values():
        if concept.startswith("us-gaap:"):
            bases.add("US GAAP")
        elif concept.startswith("ifrs-full:"):
            bases.add("IFRS")
    if len(bases) > 1:
        return "mixed"
    return bases.pop() if bases else ""


def _segment_shares(
    statements: list[FinancialStatement],
) -> tuple[tuple[str, Decimal], ...]:
    """Segment revenue shares from the latest annual statement.

    Reads stored ``segment:<name>`` items only; empty when no segment
    revenue is stored (the honest not_available case). Shares are of
    the segment total, never of an invented allocation.
    """
    annual = [s for s in statements if s.period_type == "annual"]
    if not annual:
        return ()
    latest = max(annual, key=lambda s: (s.period_end, s.filed_at))
    segments = {
        key.removeprefix("segment:"): value
        for key, value in latest.items.items()
        if key.startswith("segment:") and value > 0
    }
    total = sum(segments.values(), Decimal(0))
    if not segments or total <= 0:
        return ()
    return tuple(sorted((name, value / total) for name, value in segments.items()))


def _candidate_facts(
    db: Session, company: Company, statements: list[FinancialStatement] | None = None
) -> CandidateFacts:
    """Stored facts for criteria assessment; missing data stays unknown."""
    if statements is None:
        try:
            statements = list(list_valid_statements(db, company.company_id))
        except ValidationDomainError:
            statements = []
    annual = [s for s in statements if s.period_type == "annual" and "revenue" in s.items]
    latest = max(annual, key=lambda s: (s.period_end, s.filed_at), default=None)
    return CandidateFacts(
        company=company,
        ticker=_ticker_for(db, company),
        revenue=latest.items["revenue"] if latest is not None else None,
        revenue_currency=latest.currency if latest is not None else "",
        accounting_basis=_accounting_basis(statements),
        segment_shares=_segment_shares(statements),
    )


def suggest_peers_detailed(db: Session, company_id: str) -> PeerSuggestion:
    """Automatic cohort with inclusion/exclusion reasons for every candidate.

    Every stored company is assessed; excluded candidates are listed
    with reasons, never silently dropped (Phase 05).
    """
    company = _load_company(db, company_id)
    target_facts = _candidate_facts(db, company)
    candidates = [
        _candidate_facts(db, candidate)
        for candidate in repository.list_all_companies(db)
        if candidate.company_id != company_id
    ]
    return select_automatic_cohort(target_facts, candidates)


def compare_peers(
    db: Session,
    target_company_id: str,
    peer_company_ids: list[str],
    *,
    selection_mode: str = "manual",
    period_type: str | None = None,
) -> PeerComparison:
    """Compare the target with the supplied peers on the M3 metric set (FR-8).

    `selection_mode="automatic"` is only accepted when the supplied ids
    are exactly the automatic cohort for this target — a manual list
    can never be labelled automatic. `period_type` ("annual" or
    "quarterly") anchors target and peers on that period type;
    unspecified prefers annual whenever the target has an annual
    statement, so a later quarter never breaks the comparison.
    """
    if selection_mode not in ("manual", "automatic"):
        raise PeerDomainError("validation_error", 422)
    if period_type not in (None, "annual", "quarterly"):
        raise PeerDomainError("validation_error", 422)
    _validate_peer_list(target_company_id, peer_company_ids)
    target, target_results, target_bars, target_period_end, target_statements = (
        _load_validated_inputs(db, target_company_id)
    )
    # One peer with no usable data is excluded per metric with a reason;
    # it never aborts the whole comparison (AUD-022). An unknown peer id
    # is still a request error (404 from _load_company).
    peers: list[
        tuple[
            Company,
            str,
            _PeerResultsIndex | None,
            list[PriceBar],
            str,
            list[FinancialStatement],
        ]
    ] = []
    for peer_id in peer_company_ids:
        peer_company = _load_company(db, peer_id)
        try:
            peer, peer_results, peer_bars, _peer_period_end, peer_statements = (
                _load_validated_inputs(db, peer_id)
            )
            peers.append(
                (
                    peer,
                    _ticker_for(db, peer),
                    _index_peer_results(peer_results),
                    peer_bars,
                    "",
                    peer_statements,
                )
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
                    [],
                )
            )
    # Cohort record (selection reasons + criteria), frozen into Evidence.
    policy = load_peer_policy()
    if selection_mode == "automatic":
        suggestion = suggest_peers_detailed(db, target_company_id)
        if list(peer_company_ids) != suggestion.included_company_ids:
            raise PeerDomainError("validation_error", 422)
        cohort = suggestion.members
    else:
        cohort = manual_cohort(
            _candidate_facts(db, target, target_statements),
            [
                _candidate_facts(db, peer, peer_statements)
                for peer, _ticker, _index, _bars, _reason, peer_statements in peers
            ],
            policy=policy,
        )
    cohort_json = json.dumps([member.model_dump(mode="json") for member in cohort])
    target_statement = _target_statement(target_statements, period_type)
    if target_statement is None:
        raise PeerDomainError("insufficient_data", 422)
    target_period_end = target_statement.period_end
    target_period_type = target_statement.period_type
    target_period_results = [
        result
        for result in target_results
        if result.period_end == target_period_end
        and result.period_type in (None, target_period_type)
    ]
    # A typed result wins over a legacy untyped row for the same
    # metric and period end.
    typed_ids = {
        result.metric_id
        for result in target_period_results
        if result.period_type == target_period_type
    }
    target_period_results = [
        result
        for result in target_period_results
        if result.period_type == target_period_type or result.metric_id not in typed_ids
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
        for peer, ticker, peer_index, peer_bars, unavailable_reason, peer_statements in peers:
            matched = (
                _matched_result(peer_index, metric_id, target_period_end, target_period_type)
                if peer_index is not None
                else None
            )
            matched_statement = (
                next(
                    (
                        s
                        for s in peer_statements
                        if matched is not None
                        and s.period_end == matched.period_end
                        and s.period_type == (matched.period_type or target_period_type)
                    ),
                    None,
                )
                if matched is not None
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
                    currency=matched_statement.currency if matched_statement else "",
                    statement_version=(matched_statement.version if matched_statement else None),
                    restated=bool(
                        matched_statement
                        and (matched_statement.version > 1 or matched_statement.is_amendment)
                    ),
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
                require_known_sector=policy.require_known_sector,
                separate_financial_sector=policy.separate_financial_sector,
                target_currency=target_statement.currency if target_statement else "",
                selection_mode=selection_mode,
                cohort_json=cohort_json,
            )
        )
    comparisons = compare_all_metrics(tuple(metric_inputs))
    return PeerComparison(
        comparison_id=str(uuid4()),
        target_company_id=target_company_id,
        peer_company_ids=list(peer_company_ids),
        comparisons=comparisons,
        created_at=datetime.now(UTC),
        selection_mode=selection_mode,  # type: ignore[arg-type]
        cohort=cohort,
    )


def compare_and_persist_peers(
    db: Session,
    target_company_id: str,
    peer_company_ids: list[str],
    *,
    selection_mode: str = "manual",
    period_type: str | None = None,
) -> tuple[str, PeerComparison]:
    """Compare the target with its peers and persist the run (new snapshot)."""
    comparison = compare_peers(
        db,
        target_company_id,
        peer_company_ids,
        selection_mode=selection_mode,
        period_type=period_type,
    )
    snapshot_id = repository.save_comparison(db, comparison)
    return snapshot_id, comparison


def professional_comparison(
    db: Session,
    target_company_id: str,
    peer_company_ids: list[str],
    *,
    metric_ids: list[str] | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
) -> ProfessionalComparison:
    """Professional view: common-size, trends/CAGR, metric groups.

    Side-by-side statements are the common-size rows per company;
    trends keep one period identity each; custom periods/metrics only
    filter, never mix identities. A peer with no validated data is
    listed not_available instead of aborting the whole view.
    """
    _validate_peer_list(target_company_id, peer_company_ids)
    if period_start is not None and period_end is not None and period_start > period_end:
        raise PeerDomainError("validation_error", 422)
    company_ids = [target_company_id, *peer_company_ids]
    common_sizes = []
    trends = []
    adjustments: list[str] = []
    for company_id in company_ids:
        company = _load_company(db, company_id)
        try:
            _company, results, _bars, _latest, statements = _load_validated_inputs(db, company_id)
        except PeerDomainError as exc:
            if exc.code != "insufficient_data":
                raise
            common_sizes.append(common_size(None, company_id))
            continue
        in_range = [
            s
            for s in statements
            if (period_start is None or s.period_end >= period_start)
            and (period_end is None or s.period_end <= period_end)
        ]
        annual = [s for s in in_range if s.period_type == "annual"]
        chosen = max(
            annual or in_range,
            key=lambda s: (s.period_end, s.filed_at),
            default=None,
        )
        common_sizes.append(common_size(chosen, company_id))
        trends.extend(
            metric_trends(
                company_id,
                results,
                metric_ids=metric_ids,
                period_start=period_start,
                period_end=period_end,
            )
        )
        for statement in statements:
            if statement.version > 1 or statement.is_amendment:
                adjustments.append(
                    f"{company.name} {statement.period_end.isoformat()} "
                    f"{statement.filing_type} statement version "
                    f"{statement.version} (restated/amended; latest validated "
                    "version used, superseded version retained)"
                )
    if not adjustments:
        adjustments.append(
            "no accounting adjustments applied; reported lines are used as "
            "filed, and no restated statement version was found"
        )
    return ProfessionalComparison(
        target_company_id=target_company_id,
        peer_company_ids=list(peer_company_ids),
        period_start=period_start,
        period_end=period_end,
        common_size=common_sizes,
        trends=trends,
        metric_groups={group: list(ids) for group, ids in METRIC_GROUPS.items()},
        accounting_adjustments=adjustments,
        notes=[
            "median and range only in the comparison; no ranking or best company",
            "exposure: no stored company-level exposure data source, so the "
            "exposure group is empty rather than estimated",
            "valuation metrics need a licensed price provider; where no "
            "quote is stored they stay not available",
            "segment mix is assessed in cohort criteria when segment revenue "
            "is stored; otherwise it is not estimated",
        ],
    )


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
    "professional_comparison",
    "suggest_peers",
    "suggest_peers_detailed",
]
