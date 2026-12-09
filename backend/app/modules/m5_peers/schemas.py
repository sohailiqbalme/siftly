# m5_peers — HTTP request and response Pydantic schemas.

from pydantic import BaseModel, Field

from app.contracts.peers import PeerComparison


class PeerComparisonRequest(BaseModel):
    """Caller-supplied peer list for one comparison (FR-7)."""

    peer_company_ids: list[str] = Field(default_factory=list)


class PeerComparisonResponse(BaseModel):
    """One persisted comparison run: its snapshot id and the comparison."""

    snapshot_id: str
    comparison: PeerComparison
