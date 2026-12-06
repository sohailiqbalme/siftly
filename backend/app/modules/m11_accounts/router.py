"""M11 user accounts, login, and audit log FastAPI router (/api/v1/accounts)."""

from fastapi import APIRouter

router = APIRouter(prefix="/accounts", tags=["accounts"])
