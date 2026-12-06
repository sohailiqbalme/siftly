"""M5 peer comparison (median and range only) FastAPI router (/api/v1/peers)."""

from fastapi import APIRouter

router = APIRouter(prefix="/peers", tags=["peers"])
