# m6_evidence — FastAPI router (/api/v1/evidence).

import re
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.contracts.auth import User
from app.contracts.evidence import Evidence
from app.contracts.export_bundle import EvidenceBundle
from app.contracts.report import CompanyReport
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.core.security import check_compute_rate_limit, request_client_ip
from app.modules.m6_evidence import api
from app.modules.m6_evidence.schemas import ReportBuildResponse
from app.modules.m11_accounts.api import require_current_user

router = APIRouter(prefix="/evidence", tags=["evidence"])

_EXPORT_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
}


def _export_filename(company_id: str, report_id: str, extension: str) -> str:
    """Attachment filename from ids only; anything unsafe becomes `_`."""
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{company_id}-{report_id}")
    return f"evidence-bundle-{safe}.{extension}"


@router.post(
    "/companies/{company_id}",
    response_model=ReportBuildResponse,
    status_code=201,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
def run_company_report(
    company_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> ReportBuildResponse:
    """Build a structured company analysis report and persist it (FR-10)."""
    check_compute_rate_limit(
        "report_build",
        request_client_ip(request.client.host if request.client else None),
        default_max_requests=20,
    )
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


# Evidence bundle export (T7): the persisted report snapshot is the
# saved analysis, so the saved-analysis access rule applies — login is
# required. Snapshots are company-level and the bundle contains no
# user data, so no other user's data can ever be exported; the raw
# close is withheld (D99), calculated figures + price labelling only.
@router.get(
    "/companies/{company_id}/reports/{report_id}/export.json",
    response_model=EvidenceBundle,
    responses=_EXPORT_ERROR_RESPONSES,
)
def export_report_json(
    company_id: str,
    report_id: str,
    _user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Download one saved report snapshot as a JSON evidence bundle."""
    bundle = api.export_report_bundle(db, company_id, report_id)
    return Response(
        content=bundle.model_dump_json(indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{_export_filename(company_id, report_id, "json")}"'
            )
        },
    )


@router.get(
    "/companies/{company_id}/reports/{report_id}/export.csv",
    responses={
        **_EXPORT_ERROR_RESPONSES,
        200: {"content": {"text/csv": {"schema": {"type": "string"}}}},
    },
)
def export_report_csv(
    company_id: str,
    report_id: str,
    _user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Download one saved report snapshot as a flat CSV evidence bundle."""
    csv_text = api.export_report_csv(db, company_id, report_id)
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{_export_filename(company_id, report_id, "csv")}"'
            )
        },
    )
