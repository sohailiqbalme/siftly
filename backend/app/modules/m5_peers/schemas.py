# m5_peers — HTTP request and response Pydantic schemas.

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.contracts.peers import PeerComparison, ProfessionalComparison


class PeerComparisonRequest(BaseModel):
    """Caller-supplied peer list for one comparison (FR-7).

    Unknown fields are rejected and the peer list is capped (same cap
    as the assistant ask peer list), so a caller cannot make one
    request compare against an unbounded company set.
    """

    model_config = ConfigDict(extra="forbid")

    peer_company_ids: list[Annotated[str, Field(min_length=1, max_length=128)]] = Field(
        default_factory=list, max_length=50
    )
    selection_mode: Literal["manual", "automatic"] = "manual"
    # Anchor target and peers on this period type; omitted prefers
    # annual whenever the target has an annual statement.
    period_type: Literal["annual", "quarterly"] | None = None


class PeerComparisonResponse(BaseModel):
    """One persisted comparison run: its snapshot id and the comparison."""

    snapshot_id: str
    comparison: PeerComparison


class ProfessionalComparisonRequest(BaseModel):
    """Professional view request: peers plus custom metrics/periods."""

    model_config = ConfigDict(extra="forbid")

    peer_company_ids: list[Annotated[str, Field(min_length=1, max_length=128)]] = Field(
        default_factory=list, max_length=50
    )
    metric_ids: list[Annotated[str, Field(min_length=1, max_length=32)]] = Field(
        default_factory=list, max_length=64
    )
    period_start: date | None = None
    period_end: date | None = None


__all__ = [
    "PeerComparisonRequest",
    "PeerComparisonResponse",
    "ProfessionalComparison",
    "ProfessionalComparisonRequest",
]
