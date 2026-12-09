"""M7 explanation and claim verification FastAPI router (/api/v1/explain)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.contracts.assistant import VerifiedExplanation
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.modules.m7_explain_verify import api
from app.modules.m7_explain_verify.schemas import ExplainRequest, VerifyRequest

router = APIRouter(prefix="/explain", tags=["explain"])


@router.post(
    "/companies/{company_id}/findings/{rule_id}",
    response_model=VerifiedExplanation,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def explain_company_finding(
    company_id: str,
    rule_id: str,
    body: ExplainRequest | None = None,
    db: Session = Depends(get_db),
) -> VerifiedExplanation:
    """Explain one persisted risk finding, verified against its Evidence (FR-11)."""
    return api.explain_finding(
        db, company_id, rule_id, question=body.question if body else None
    )


@router.post(
    "/companies/{company_id}/reports",
    response_model=VerifiedExplanation,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def explain_company_report(
    company_id: str,
    body: ExplainRequest | None = None,
    db: Session = Depends(get_db),
) -> VerifiedExplanation:
    """Explain the latest report, verified against every figure's Evidence (FR-11)."""
    return api.explain_report(
        db, company_id, question=body.question if body else None
    )


@router.post(
    "/verify",
    response_model=VerifiedExplanation,
)
def verify_draft_statements(body: VerifyRequest) -> VerifiedExplanation:
    """Verify a caller-supplied draft against its evidence (FR-11)."""
    return api.verify_statements(body.statements, body.evidence, body.findings)
