# m3_analysis — FastAPI router (/api/v1/analysis).

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.contracts.metrics import MetricResult
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.core.security import check_compute_rate_limit, request_client_ip
from app.modules.m3_analysis import api
from app.modules.m3_analysis.schemas import MetricCalculationResponse

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post(
    "/companies/{company_id}",
    response_model=MetricCalculationResponse,
    status_code=201,
    responses={404: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
)
def run_company_metrics(
    company_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> MetricCalculationResponse:
    """Calculate all 26 metrics for `company_id` and persist them (new snapshot)."""
    check_compute_rate_limit(
        "metrics_compute",
        request_client_ip(request.client.host if request.client else None),
        default_max_requests=30,
    )
    snapshot_id, results = api.calculate_and_persist_metrics(db, company_id)
    return MetricCalculationResponse(
        snapshot_id=snapshot_id, company_id=company_id, results=results
    )


@router.get(
    "/companies/{company_id}",
    response_model=list[MetricResult],
    responses={404: {"model": ErrorResponse}},
)
def fetch_latest_metrics(
    company_id: str,
    db: Session = Depends(get_db),
) -> list[MetricResult]:
    """Return the latest persisted metric results for `company_id`."""
    return api.list_latest_metrics(db, company_id)


@router.get(
    "/companies/{company_id}/metrics/{metric_id}",
    response_model=MetricResult,
    responses={404: {"model": ErrorResponse}},
)
def fetch_latest_metric(
    company_id: str,
    metric_id: str,
    db: Session = Depends(get_db),
) -> MetricResult:
    """Return the latest-period persisted result for one metric."""
    return api.get_latest_metric(db, company_id, metric_id)
