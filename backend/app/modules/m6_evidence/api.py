"""M6 evidence public Python facade. Other modules import only this file."""

from datetime import UTC, date, datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.contracts.canonical import Company, DataQualityReport
from app.contracts.evidence import Evidence
from app.contracts.export_bundle import EvidenceBundle
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison
from app.contracts.report import (
    CompanyReport,
    HistoricalReportComparison,
    SavedReportSummary,
)
from app.contracts.risk import RiskFinding
from app.contracts.filing_events import FilingEventCheck
from app.modules.m1_acquisition.api import get_filing_event_check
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
from app.modules.m6_evidence.domain.export_pdf import bundle_to_pdf
from app.modules.m6_evidence.domain.export_xlsx import bundle_to_xlsx
from app.modules.m6_evidence.domain.historical import compare_reports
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


def build_report(
    db: Session,
    company_id: str,
    *,
    period_start: date | None = None,
    period_end: date | None = None,
    allow_empty: bool = False,
) -> CompanyReport:
    """Assemble a report from the latest persisted runs (no persistence).

    Custom periods filter figures by period end; a peer comparison
    outside the range reads not_available instead of being mixed in.
    `allow_empty` builds the honest empty-data report for a known
    company with no validated statements (every section explains why);
    without it that case stays `insufficient_data` as before.
    """
    if period_start is not None and period_end is not None and period_start > period_end:
        raise ReportDomainError("validation_error", 422)
    try:
        company = _validate_company_has_data(db, company_id)
    except ReportDomainError as exc:
        if not (allow_empty and exc.code == "insufficient_data"):
            raise
        try:
            company = get_company(db, company_id)
        except ValidationDomainError as inner:
            raise ReportDomainError(inner.code, inner.status_code) from inner
        return assemble_report(
            report_id=str(uuid4()),
            company_id=company_id,
            created_at=datetime.now(UTC),
            metrics=None,
            findings=None,
            comparison=None,
            data_quality=None,
            company=company,
            statements=[],
            period_start=period_start,
            period_end=period_end,
        )
    metrics, findings, comparison, data_quality = _load_latest_sections(
        db, company_id, company=company
    )
    # Fault isolation: a filing-event read failure leaves the recent
    # developments section honestly unavailable, never the whole report.
    filing_event_check: FilingEventCheck | None
    try:
        filing_event_check = get_filing_event_check(db, company_id)
    except Exception:  # noqa: BLE001 - section-level fallback by design
        filing_event_check = None
    try:
        statements = list_valid_statements(db, company_id)
    except ValidationDomainError as exc:
        raise ReportDomainError(exc.code, exc.status_code) from exc
    return assemble_report(
        report_id=str(uuid4()),
        company_id=company_id,
        created_at=datetime.now(UTC),
        metrics=metrics,
        findings=findings,
        comparison=comparison,
        data_quality=data_quality,
        company=company,
        statements=statements,
        period_start=period_start,
        period_end=period_end,
        filing_event_check=filing_event_check,
    )


def build_and_persist_report(
    db: Session,
    company_id: str,
    *,
    period_start: date | None = None,
    period_end: date | None = None,
    allow_empty: bool = False,
) -> tuple[str, CompanyReport]:
    """Assemble a report and persist it under a new snapshot id (never an edit)."""
    report = build_report(
        db,
        company_id,
        period_start=period_start,
        period_end=period_end,
        allow_empty=allow_empty,
    )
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

    RM-08 / AUD-023 zero-live-join: only the frozen snapshot row is
    read. No live company or M2 statement rows are joined, so a later
    restatement cannot change an exported snapshot; legacy snapshots
    export explicit-unknown provenance. Unknown company/report raises
    `not_found` (404) indistinguishably. No user data, never the raw
    close (D99); the HTTP layer requires login (saved-analysis rule).
    """
    report = repository.get_report(db, company_id, report_id)
    if report is None:
        raise ReportDomainError("not_found", 404)
    return build_evidence_bundle(report, exported_at=datetime.now(UTC))


def export_report_csv(db: Session, company_id: str, report_id: str) -> str:
    """Export one persisted report snapshot as flat CSV (see bundle)."""
    return bundle_to_csv(export_report_bundle(db, company_id, report_id))


def list_saved_reports(db: Session, company_id: str) -> list[SavedReportSummary]:
    """Saved immutable report snapshots for a company, newest first."""
    try:
        get_company(db, company_id)
    except ValidationDomainError as exc:
        raise ReportDomainError(exc.code, exc.status_code) from exc
    return repository.list_reports(db, company_id)


def compare_saved_reports(
    db: Session, company_id: str, earlier_report_id: str, later_report_id: str
) -> HistoricalReportComparison:
    """Exact historical comparison of two saved snapshots (no recalculation)."""
    try:
        get_company(db, company_id)
    except ValidationDomainError as exc:
        raise ReportDomainError(exc.code, exc.status_code) from exc
    earlier = repository.get_report(db, company_id, earlier_report_id)
    later = repository.get_report(db, company_id, later_report_id)
    if earlier is None or later is None:
        raise ReportDomainError("not_found", 404)
    return compare_reports(earlier, later)


def export_report_pdf(
    db: Session, company_id: str, report_id: str, *, language: str = "en"
) -> bytes:
    """Export one persisted snapshot as PDF (see bundle; login at HTTP)."""
    if language not in ("en", "ur"):
        raise ReportDomainError("validation_error", 422)
    return bundle_to_pdf(export_report_bundle(db, company_id, report_id), language=language)


def export_report_xlsx(
    db: Session, company_id: str, report_id: str, *, language: str = "en"
) -> bytes:
    """Export one persisted snapshot as XLSX (see bundle; login at HTTP)."""
    if language not in ("en", "ur"):
        raise ReportDomainError("validation_error", 422)
    return bundle_to_xlsx(export_report_bundle(db, company_id, report_id), language=language)


__all__ = [
    "ReportDomainError",
    "ReportImmutabilityError",
    "build_and_persist_report",
    "build_report",
    "compare_saved_reports",
    "export_report_bundle",
    "export_report_csv",
    "export_report_pdf",
    "export_report_xlsx",
    "list_saved_reports",
    "get_figure_evidence",
    "list_latest_report",
]
