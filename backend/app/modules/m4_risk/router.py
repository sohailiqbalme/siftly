# m4_risk — FastAPI router (/api/v1/risk).

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.contracts.risk import RiskFinding
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.core.security import check_compute_rate_limit, request_client_ip
from app.modules.m4_risk import api
from app.modules.m4_risk.schemas import RiskEvaluationResponse

router = APIRouter(prefix="/risk", tags=["risk"])


@router.post(
    "/companies/{company_id}",
    response_model=RiskEvaluationResponse,
    status_code=201,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
def run_company_risk_rules(
    company_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> RiskEvaluationResponse:
    """Evaluate all 8 risk rules for `company_id` and persist them (new snapshot)."""
    check_compute_rate_limit(
        "risk_compute",
        request_client_ip(request.client.host if request.client else None),
        default_max_requests=30,
    )
    snapshot_id, findings = api.evaluate_and_persist_rules(db, company_id)
    return RiskEvaluationResponse(snapshot_id=snapshot_id, company_id=company_id, findings=findings)


@router.get(
    "/companies/{company_id}",
    response_model=list[RiskFinding],
    responses={404: {"model": ErrorResponse}},
)
def fetch_latest_findings(
    company_id: str,
    db: Session = Depends(get_db),
) -> list[RiskFinding]:
    """Return the latest persisted risk findings for `company_id`."""
    return api.list_latest_findings(db, company_id)


@router.get(
    "/companies/{company_id}/rules/{rule_id}",
    response_model=RiskFinding,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def fetch_one_rule_finding(
    company_id: str,
    rule_id: str,
    db: Session = Depends(get_db),
) -> RiskFinding:
    """Evaluate one risk rule for `company_id` (no persistence)."""
    return api.evaluate_rule(db, company_id, rule_id)
