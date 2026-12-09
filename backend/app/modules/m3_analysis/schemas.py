# m3_analysis — HTTP request and response Pydantic schemas.

from pydantic import BaseModel

from app.contracts.metrics import MetricResult


class MetricCalculationResponse(BaseModel):
    """One persisted calculation run: its snapshot id and every metric result."""

    snapshot_id: str
    company_id: str
    results: list[MetricResult]
