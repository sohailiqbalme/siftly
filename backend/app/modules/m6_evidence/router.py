# m6_evidence — FastAPI router (/api/v1/evidence).

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.contracts.evidence import Evidence
from app.contracts.report import CompanyReport
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.modules.m6_evidence import api
from app.modules.m6_evidence.schemas import ReportBuildResponse

router = APIRouter(prefix="/evidence", tags=["evidence"])


@router.post(
    "/companies/{company_id}",
    response_model=ReportBuildResponse,
    status_code=201,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
def run_company_report(
    company_id: str,
    db: Session = Depends(get_db),
) -> ReportBuildResponse:
    """Build a structured company analysis report and persist it (FR-10)."""
    snapshot_id, report = api.build_and_persist_report(db, company_id)
    return ReportBuildResponse(snapshot_id=snapshot_id, report=report)


@router.get(
    "/companies/{company_id}",
    response_model=CompanyReport,
    responses={404: {"model": ErrorResponse}},
)
def fetch_latest_report(
    company_id: str,
    db: Session = Depends(get_db),
) -> CompanyReport:
    """Return the latest persisted report for `company_id`."""
    return api.list_latest_report(db, company_id)


@router.get(
    "/companies/{company_id}/reports/{report_id}/figures/{figure_id}",
    response_model=Evidence,
    responses={404: {"model": ErrorResponse}},
)
def fetch_figure_evidence(
    company_id: str,
    report_id: str,
    figure_id: str,
    db: Session = Depends(get_db),
) -> Evidence:
    """Return the full Evidence record for one figure in a stored report."""
    return api.get_figure_evidence(db, company_id, report_id, figure_id)
