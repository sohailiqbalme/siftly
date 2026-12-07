"""M2 data validation and canonical model FastAPI router (/api/v1/validation)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.contracts.canonical import DataQualityReport
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.modules.m2_validation import api
from app.modules.m2_validation.schemas import ValidationBatchResponse

router = APIRouter(prefix="/validation", tags=["validation"])


@router.post(
    "/companies/{company_id}",
    response_model=DataQualityReport,
    responses={404: {"model": ErrorResponse}},
)
def run_company_validation(
    company_id: str,
    db: Session = Depends(get_db),
) -> DataQualityReport:
    """Run all 3 tiers of canonical validation for `company_id` and store D1 outcomes."""
    return api.validate_company(db, company_id)


@router.post(
    "/all",
    response_model=ValidationBatchResponse,
)
def run_validate_all(
    db: Session = Depends(get_db),
) -> ValidationBatchResponse:
    """Validate every canonical company stored in the database."""
    return ValidationBatchResponse(reports=api.validate_all(db))


@router.get(
    "/companies/{company_id}/report",
    response_model=DataQualityReport,
    responses={404: {"model": ErrorResponse}},
)
def fetch_latest_validation_report(
    company_id: str,
    db: Session = Depends(get_db),
) -> DataQualityReport:
    """Return the latest persisted DataQualityReport for `company_id`."""
    return api.get_latest_report(db, company_id)
