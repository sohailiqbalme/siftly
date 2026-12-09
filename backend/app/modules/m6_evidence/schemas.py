"""M6 evidence, provenance, and immutable snapshots HTTP request and response Pydantic schemas."""

from pydantic import BaseModel

from app.contracts.report import CompanyReport


class ReportBuildResponse(BaseModel):
    """One persisted report run: its snapshot id and the report."""

    snapshot_id: str
    report: CompanyReport
