# m5_peers — HTTP request and response Pydantic schemas.

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.contracts.peers import PeerComparison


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


class PeerComparisonResponse(BaseModel):
    """One persisted comparison run: its snapshot id and the comparison."""

    snapshot_id: str
    comparison: PeerComparison
