"""M4 risk rules and divergence detection FastAPI router (/api/v1/risk)."""

from fastapi import APIRouter

router = APIRouter(prefix="/risk", tags=["risk"])
