"""M2 data validation and canonical model FastAPI router (/api/v1/validation)."""

from fastapi import APIRouter

router = APIRouter(prefix="/validation", tags=["validation"])
