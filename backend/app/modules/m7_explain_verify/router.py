"""M7 explanation and claim verification FastAPI router (/api/v1/explain).

Auth posture: these endpoints are currently unauthenticated (no login
gate) — they explain already-computed company analysis and verify
caller-supplied drafts. They are per-IP rate limited, and real LLM
generations additionally sit behind the daily quota guard in `api.py`.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.contracts.assistant import VerifiedExplanation
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.modules.m7_explain_verify import api
from app.modules.m7_explain_verify.domain.rate_limit import (
    check_explain_rate_limit,
    check_verify_rate_limit,
)
from app.modules.m7_explain_verify.schemas import ExplainRequest, VerifyRequest

router = APIRouter(prefix="/explain", tags=["explain"])


def _client_ip(request: Request) -> str:
    """The direct client IP for rate limiting ("unknown" when absent)."""
    return request.client.host if request.client is not None else "unknown"


@router.post(
    "/companies/{company_id}/findings/{rule_id}",
    response_model=VerifiedExplanation,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
def explain_company_finding(
    company_id: str,
    rule_id: str,
    request: Request,
    body: ExplainRequest | None = None,
    db: Session = Depends(get_db),
) -> VerifiedExplanation:
    """Explain one persisted risk finding, verified against its Evidence (FR-11)."""
    check_explain_rate_limit(_client_ip(request))
    return api.explain_finding(
        db,
        company_id,
        rule_id,
        question=body.question if body else None,
        language=body.language if body else None,
    )


@router.post(
    "/companies/{company_id}/reports",
    response_model=VerifiedExplanation,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
def explain_company_report(
    company_id: str,
    request: Request,
    body: ExplainRequest | None = None,
    db: Session = Depends(get_db),
) -> VerifiedExplanation:
    """Explain the latest report, verified against every figure's Evidence (FR-11)."""
    check_explain_rate_limit(_client_ip(request))
    return api.explain_report(
        db,
        company_id,
        question=body.question if body else None,
        language=body.language if body else None,
    )


@router.post(
    "/verify",
    response_model=VerifiedExplanation,
    responses={429: {"model": ErrorResponse}},
)
def verify_draft_statements(body: VerifyRequest, request: Request) -> VerifiedExplanation:
    """Verify a caller-supplied draft against its evidence (FR-11)."""
    check_verify_rate_limit(_client_ip(request))
    return api.verify_statements(body.statements, body.evidence, body.findings)
