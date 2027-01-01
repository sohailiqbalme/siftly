# m5_peers — FastAPI router (/api/v1/peers).

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.contracts.canonical import Company
from app.contracts.peers import PeerComparison, PeerSuggestion, ProfessionalComparison
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.core.security import check_compute_rate_limit, request_client_ip
from app.modules.m5_peers import api
from app.modules.m5_peers.schemas import (
    PeerComparisonRequest,
    PeerComparisonResponse,
    ProfessionalComparisonRequest,
)

router = APIRouter(prefix="/peers", tags=["peers"])


@router.get(
    "/companies/{company_id}/suggestions",
    response_model=list[Company],
    responses={404: {"model": ErrorResponse}},
)
def fetch_peer_suggestions(
    company_id: str,
    db: Session = Depends(get_db),
) -> list[Company]:
    """Suggest peers from the target company's stored sector (FR-7)."""
    return api.suggest_peers(db, company_id)


@router.get(
    "/companies/{company_id}/suggestions/detailed",
    response_model=PeerSuggestion,
    responses={404: {"model": ErrorResponse}},
)
def fetch_peer_suggestions_detailed(
    company_id: str,
    db: Session = Depends(get_db),
) -> PeerSuggestion:
    """Automatic cohort with inclusion/exclusion reasons (FR-7)."""
    return api.suggest_peers_detailed(db, company_id)


@router.post(
    "/companies/{company_id}/professional",
    response_model=ProfessionalComparison,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
def run_professional_comparison(
    company_id: str,
    payload: ProfessionalComparisonRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ProfessionalComparison:
    """Professional view: common-size, trends/CAGR, groups (Phase 05)."""
    check_compute_rate_limit(
        "peers_compute",
        request_client_ip(request.client.host if request.client else None),
        default_max_requests=30,
    )
    return api.professional_comparison(
        db,
        company_id,
        payload.peer_company_ids,
        metric_ids=payload.metric_ids or None,
        period_start=payload.period_start,
        period_end=payload.period_end,
    )


@router.post(
    "/companies/{company_id}",
    response_model=PeerComparisonResponse,
    status_code=201,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
def run_peer_comparison(
    company_id: str,
    payload: PeerComparisonRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PeerComparisonResponse:
    """Compare the target with the supplied peers and persist the run (FR-8)."""
    check_compute_rate_limit(
        "peers_compute",
        request_client_ip(request.client.host if request.client else None),
        default_max_requests=30,
    )
    snapshot_id, comparison = api.compare_and_persist_peers(
        db,
        company_id,
        payload.peer_company_ids,
        selection_mode=payload.selection_mode,
        period_type=payload.period_type,
    )
    return PeerComparisonResponse(snapshot_id=snapshot_id, comparison=comparison)


@router.get(
    "/companies/{company_id}",
    response_model=PeerComparison,
    responses={404: {"model": ErrorResponse}},
)
def fetch_latest_comparison(
    company_id: str,
    db: Session = Depends(get_db),
) -> PeerComparison:
    """Return the latest persisted peer comparison for `company_id`."""
    return api.list_latest_comparison(db, company_id)
