"""Evidence and immutable snapshot contracts (FR-9, M6)."""

from typing import Literal

from pydantic import BaseModel, Field

from app.contracts.value_types import STRICT_FROZEN_CONFIG, UtcDatetime

OutputLabel = Literal[
    "provider_retrieved",
    "system_calculated",
    "rule_produced",
    "llm_generated",
]


class Evidence(BaseModel):
    """Provenance record attached to every displayed value, finding, or statement (FR-9)."""

    model_config = STRICT_FROZEN_CONFIG

    source: str = Field(min_length=1, description="Provider or filing source, e.g. SEC EDGAR.")
    filing_or_field: str = Field(min_length=1, description="Filing ID, table, or field reference.")
    formula: str = Field(min_length=1, description="Formula expression or 'provider value'.")
    inputs: dict[str, str] = Field(
        default_factory=dict, description="Input names mapped to stringified Decimal/period values."
    )
    timestamp: UtcDatetime = Field(description="Timezone-aware UTC time when evidence was built.")
    version: str = Field(min_length=1, description="Formula, rule, or threshold version.")
    result: str = Field(min_length=1, description="Result value supported by this evidence.")
    output_label: OutputLabel = Field(
        description="FR-9 classification: provider, calculated, rule, or LLM text."
    )
    contract_version: str = Field(default="1.0.0", min_length=1)


class AnalysisSnapshot(BaseModel):
    """Immutable snapshot of a completed company analysis (FR-9, M6)."""

    model_config = STRICT_FROZEN_CONFIG

    snapshot_id: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    created_at: UtcDatetime
    schema_version: str = Field(default="1.0.0", min_length=1)
    contract_version: str = Field(default="1.0.0", min_length=1)
    evidence_records: list[Evidence] = Field(default_factory=list)
