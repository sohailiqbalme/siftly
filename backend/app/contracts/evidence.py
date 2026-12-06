"""DRAFT: Evidence model. Needs team approval.

This is the most important contract in the system. Every number shown to a user must
have an Evidence record. Do not build on this model until a human approves it.
"""

from datetime import datetime

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    """What a number came from: its source, its calculation, and its version.

    DRAFT: needs team approval.
    """

    source: str = Field(description="Where the value came from, e.g. SEC EDGAR filing.")
    filing_or_field: str = Field(description="The filing or field the value came from.")
    formula: str = Field(description="The formula used, or 'provider value' if none.")
    inputs: dict[str, str] = Field(
        default_factory=dict, description="Input values, as name to value."
    )
    timestamp: datetime = Field(description="When the evidence was recorded.")
    version: str = Field(description="Version of the formula, rule or threshold used.")
    result: str = Field(description="The value this evidence supports.")
