"""M6 evidence public Python facade. Other modules import only this file."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.contracts.canonical import Company, DataQualityReport
from app.contracts.evidence import Evidence
from app.contracts.export_bundle import EvidenceBundle
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison
from app.contracts.report import CompanyReport
from app.contracts.risk import RiskFinding
from app.modules.m2_validation.api import (
    ValidationDomainError,
    get_company,
    get_latest_report,
    list_valid_statements,
)
from app.modules.m3_analysis.api import AnalysisDomainError, list_latest_metrics
from app.modules.m4_risk.api import RiskDomainError, list_latest_findings
from app.modules.m5_peers.api import PeerDomainError, list_latest_comparison
from app.modules.m6_evidence import repository
from app.modules.m6_evidence.domain.errors import ReportDomainError
from app.modules.m6_evidence.domain.evidence_view import find_figure_evidence
from app.modules.m6_evidence.domain.export_bundle import build_evidence_bundle
from app.modules.m6_evidence.domain.export_csv import bundle_to_csv
from app.modules.m6_evidence.domain.report_builder import build_report as assemble_report
from app.modules.m6_evidence.models import ReportImmutabilityError


def _validate_company_has_data(db: Session, company_id: str) -> Company:
    """Check the company exists and has validated statements, before any read-back.

    Unknown company raises `not_found` (404); a company with no validated
    statements raises `insufficient_data` (422). Checking first means a
    load failure is never misreported as 404 (Step 6 lesson 2). Returns the
    verified company so the section reads below can share this one check
    instead of each repeating it.
    """
    try:
        company = get_company(db, company_id)
        statements = list_valid_statements(db, company_id)
    except ValidationDomainError as exc:
        raise ReportDomainError(exc.code, exc.status_code) from exc
    if not statements:
        raise ReportDomainError("insufficient_data", 422)
    return company


def _load_latest_sections(
    db: Session,
    company_id: str,
    *,
    company: Company | None = None,
) -> tuple[
    list[MetricResult] | None,
    list[RiskFinding] | None,
    PeerComparison | None,
    DataQualityReport | None,
]:
    """Read the latest persisted runs; a missing run means its section is absent.

    Each module's `not_found` means "no persisted run yet" here (the company
    was already checked), so it maps to None. Any other domain error keeps
    its code and status. The company is checked once here and passed to the
    section reads, instead of each read repeating the lookup.
    """
    if company is None:
        try:
            company = get_company(db, company_id)
        except ValidationDomainError as exc:
            raise ReportDomainError(exc.code, exc.status_code) from exc
    elif company.company_id != company_id:
        raise ReportDomainError("not_found", 404)
    try:
        metrics = list_latest_metrics(db, company_id, company=company)
    except AnalysisDomainError as exc:
        if exc.code != "not_found":
            raise ReportDomainError(exc.code, exc.status_code) from exc
        metrics = None
    try:
        findings = list_latest_findings(db, company_id, company=company)
    except RiskDomainError as exc:
        if exc.code != "not_found":
            raise ReportDomainError(exc.code, exc.status_code) from exc
        findings = None
    try:
        comparison = list_latest_comparison(db, company_id, company=company)
    except PeerDomainError as exc:
        if exc.code != "not_found":
            raise ReportDomainError(exc.code, exc.status_code) from exc
        comparison = None
    try:
        data_quality = get_latest_report(db, company_id)
    except ValidationDomainError as exc:
        if exc.code != "not_found":
            raise ReportDomainError(exc.code, exc.status_code) from exc
        data_quality = None
    return metrics, findings, comparison, data_quality


def build_report(db: Session, company_id: str) -> CompanyReport:
    """Assemble a report from the latest persisted runs (no persistence)."""
    company = _validate_company_has_data(db, company_id)
    metrics, findings, comparison, data_quality = _load_latest_sections(
        db, company_id, company=company
    )
    return assemble_report(
        report_id=str(uuid4()),
        company_id=company_id,
        created_at=datetime.now(UTC),
        metrics=metrics,
        findings=findings,
        comparison=comparison,
        data_quality=data_quality,
    )


def build_and_persist_report(db: Session, company_id: str) -> tuple[str, CompanyReport]:
    """Assemble a report and persist it under a new snapshot id (never an edit)."""
    report = build_report(db, company_id)
    snapshot_id = repository.save_report(db, report)
    return snapshot_id, report


def list_latest_report(db: Session, company_id: str) -> CompanyReport:
    """Return the latest persisted report for `company_id` or raise 404."""
    try:
        get_company(db, company_id)
    except ValidationDomainError as exc:
        raise ReportDomainError(exc.code, exc.status_code) from exc
    report = repository.list_latest_report(db, company_id)
    if report is None:
        raise ReportDomainError("not_found", 404)
    return report


def get_figure_evidence(db: Session, company_id: str, report_id: str, figure_id: str) -> Evidence:
    """Return the full Evidence record for one figure in a stored report.

    The company is checked before the report is loaded, so a load failure
    is never misreported as 404 (Step 6 lesson 2).
    """
    try:
        get_company(db, company_id)
    except ValidationDomainError as exc:
        raise ReportDomainError(exc.code, exc.status_code) from exc
    report = repository.get_report(db, company_id, report_id)
    if report is None:
        raise ReportDomainError("not_found", 404)
    evidence = find_figure_evidence(report, figure_id)
    if evidence is None:
        raise ReportDomainError("not_found", 404)
    return evidence


def export_report_bundle(db: Session, company_id: str, report_id: str) -> EvidenceBundle:
    """Export one persisted report snapshot as a portable evidence bundle.

    The snapshot is the saved analysis: figures and frozen Evidence
    inputs come from the stored report, provenance (filing, period,
    filed date) is enriched from validated statements read through the
    M2 public API. Unknown company or report raises `not_found` (404);
    a report belonging to another company is indistinguishable from a
    missing one. The bundle carries no user data and never the raw
    close (D99); the HTTP layer requires login (saved-analysis rule).
    """
    try:
        company = get_company(db, company_id)
    except ValidationDomainError as exc:
        raise ReportDomainError(exc.code, exc.status_code) from exc
    report = repository.get_report(db, company_id, report_id)
    if report is None:
        raise ReportDomainError("not_found", 404)
    try:
        statements = list_valid_statements(db, company_id)
    except ValidationDomainError as exc:
        raise ReportDomainError(exc.code, exc.status_code) from exc
    return build_evidence_bundle(report, company, statements, exported_at=datetime.now(UTC))


def export_report_csv(db: Session, company_id: str, report_id: str) -> str:
    """Export one persisted report snapshot as flat CSV (see bundle)."""
    return bundle_to_csv(export_report_bundle(db, company_id, report_id))


__all__ = [
    "ReportDomainError",
    "ReportImmutabilityError",
    "build_and_persist_report",
    "build_report",
    "export_report_bundle",
    "export_report_csv",
    "get_figure_evidence",
    "list_latest_report",
]
