"""M6 evidence, provenance, and immutable snapshots FastAPI router (/api/v1/evidence)."""

from fastapi import APIRouter

router = APIRouter(prefix="/evidence", tags=["evidence"])
