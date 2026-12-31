# m3_analysis — public Python facade. Other modules import only this file.

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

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
from app.modules.m3_analysis.domain.errors import AnalysisDomainError, MetricUnavailable
from app.modules.m3_analysis.domain.inputs import PRICE_METRIC_IDS, FormulaInputs
from app.modules.m3_analysis.domain.outcome import FORMULA_VERSION
from app.modules.m3_analysis.domain.registry import metric_definitions


@dataclass(frozen=True)
class MetricCatalogueEntry:
    """One published formula-catalogue entry, without its calculator.

    The standalone assistant (M8) explains what a figure means from
    this catalogue alone — name, group, unit and formula text from
    `config/metrics.yaml` plus the registry — never a company value.
    """

    metric_id: str
    name: str
    group: str
    unit: str
    formula: str


def list_metric_catalogue() -> tuple[MetricCatalogueEntry, ...]:
    """Return the published metric catalogue in registry order."""
    return tuple(
        MetricCatalogueEntry(
            metric_id=definition.metric_id,
            name=definition.name,
            group=definition.group,
            unit=definition.unit,
            formula=definition.formula,
        )
        for definition in metric_definitions()
    )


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


def recompute_metric(
    metric_id: str,
    *,
    current: Mapping[str, Decimal],
    prior: Mapping[str, Decimal] | None,
    prior2: Mapping[str, Decimal] | None,
    sector: str,
) -> tuple[str, Decimal | None, str]:
    """Recompute one metric from bundle inputs (evidence export, T7).

    Returns ``(status, value, reason)`` mirroring the engine: a sector
    exclusion is ``not_applicable``, a formula that cannot produce a
    value is its fail-closed status, otherwise ``computed``. The share
    price is never an input here — the raw close is withheld from
    exports (D99), so a price metric recomputes to ``insufficient_data``
    and callers must report it as not recomputable, never guess a close.
    An unknown metric id raises ``AnalysisDomainError("not_found", 404)``.
    """
    definitions = {definition.metric_id: definition for definition in metric_definitions()}
    definition = definitions.get(metric_id)
    if definition is None:
        raise AnalysisDomainError("not_found", 404)
    if sector in definition.exclude_sectors:
        return (
            "not_applicable",
            None,
            f"{definition.name} does not apply to the {sector} sector.",
        )
    try:
        value = definition.calculate(
            FormulaInputs(
                metric_id=metric_id,
                current=current,
                prior=prior,
                prior2=prior2,
                share_price=None,
                sector=sector,
            )
        )
    except MetricUnavailable as exc:
        return exc.status, None, exc.reason
    return "computed", value, ""


__all__ = [
    # Price metrics consume the withheld raw close (D99); exported
    # bundles carry their calculated figure + price labelling only, so
    # they are not independently recomputable from a bundle.
    "FORMULA_VERSION",
    "PRICE_METRIC_IDS",
    "AnalysisDomainError",
    "MetricCatalogueEntry",
    "calculate_and_persist_metrics",
    "calculate_metrics",
    "get_latest_metric",
    "list_latest_metrics",
    "list_metric_catalogue",
    "recompute_metric",
]
