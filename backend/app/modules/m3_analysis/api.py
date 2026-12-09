# m3_analysis — public Python facade. Other modules import only this file.

from sqlalchemy.orm import Session

from app.contracts.canonical import Company, FinancialStatement, PriceBar
from app.contracts.metrics import MetricResult
from app.modules.m2_validation.api import (
    LoadedCompanyBundle,
    ValidationDomainError,
    get_company,
    list_valid_price_bars,
    list_valid_statements,
    load_company_bundle,
)
from app.modules.m3_analysis import repository
from app.modules.m3_analysis.domain.engine import calculate_company_metrics
from app.modules.m3_analysis.domain.errors import AnalysisDomainError


def _load_validated_inputs(
    db: Session,
    company_id: str,
    *,
    bundle: LoadedCompanyBundle | None = None,
) -> tuple[Company, list[FinancialStatement], list[PriceBar]]:
    """Load the company and its validated statements and price bars, or raise 404.

    Pass a bundle loaded once via `load_company_bundle` to share it between
    the statement and price-bar reads; when omitted the bundle is loaded here.
    """
    try:
        company = get_company(db, company_id)
        loaded = bundle if bundle is not None else load_company_bundle(db, company_id)
        statements = list_valid_statements(db, company_id, bundle=loaded)
        price_bars = list_valid_price_bars(db, company_id, bundle=loaded)
    except ValidationDomainError as exc:
        raise AnalysisDomainError(exc.code, exc.status_code) from exc
    return company, statements, price_bars


def calculate_metrics(
    db: Session,
    company_id: str,
    *,
    bundle: LoadedCompanyBundle | None = None,
) -> list[MetricResult]:
    """Calculate all 26 metrics for `company_id` from validated rows only."""
    company, statements, price_bars = _load_validated_inputs(db, company_id, bundle=bundle)
    return calculate_company_metrics(company, statements, price_bars)


def calculate_and_persist_metrics(db: Session, company_id: str) -> tuple[str, list[MetricResult]]:
    """Calculate all metrics and persist them under a new snapshot id (never an edit)."""
    results = calculate_metrics(db, company_id)
    snapshot_id = repository.save_metric_results(db, company_id, results)
    return snapshot_id, results


def list_latest_metrics(
    db: Session,
    company_id: str,
    *,
    company: Company | None = None,
) -> list[MetricResult]:
    """Return the latest persisted metric results for `company_id` or raise 404.

    Pass a company already verified by the caller to skip the repeat
    existence check; when omitted the company is looked up here.
    """
    if company is None:
        try:
            get_company(db, company_id)
        except ValidationDomainError as exc:
            raise AnalysisDomainError(exc.code, exc.status_code) from exc
    elif company.company_id != company_id:
        raise AnalysisDomainError("not_found", 404)
    results = repository.list_latest_metric_results(db, company_id)
    if not results:
        raise AnalysisDomainError("not_found", 404)
    return results


def get_latest_metric(db: Session, company_id: str, metric_id: str) -> MetricResult:
    """Return the latest-period persisted result for one metric or raise 404.

    m-P12: the single metric is filtered at the DB level via
    `repository.get_latest_metric_result` instead of loading the whole
    latest run and filtering in Python.
    """
    try:
        get_company(db, company_id)
    except ValidationDomainError as exc:
        raise AnalysisDomainError(exc.code, exc.status_code) from exc
    result = repository.get_latest_metric_result(db, company_id, metric_id)
    if result is None:
        raise AnalysisDomainError("not_found", 404)
    return result


__all__ = [
    "AnalysisDomainError",
    "calculate_and_persist_metrics",
    "calculate_metrics",
    "get_latest_metric",
    "list_latest_metrics",
]
