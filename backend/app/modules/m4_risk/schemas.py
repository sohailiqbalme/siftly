# m4_risk — HTTP request and response Pydantic schemas.

from pydantic import BaseModel

from app.contracts.risk import RiskFinding


class RiskEvaluationResponse(BaseModel):
    """One persisted risk evaluation run: its snapshot id and every finding."""

    snapshot_id: str
    company_id: str
    findings: list[RiskFinding]
