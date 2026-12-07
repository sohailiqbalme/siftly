"""M2 data validation and canonical model HTTP request and response Pydantic schemas."""

from pydantic import BaseModel

from app.contracts.canonical import DataQualityReport


class ValidationBatchResponse(BaseModel):
    """Summary of validating all persisted companies."""

    reports: list[DataQualityReport]
