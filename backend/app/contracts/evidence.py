"""Evidence and immutable snapshot contracts (FR-9, M6)."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.contracts.provenance import FactKind
from app.contracts.value_types import STRICT_FROZEN_CONFIG, UtcDatetime

# D99: the raw close is never returned or displayed (free-tier licences
# are non-display). Any evidence input that would carry it — the bare
# ``share_price`` key or a period-prefixed variant — is redacted to this
# non-numeric marker at the contract boundary, so even evidence rows
# stored before the source fix cannot leak the close through the API,
# the UI, or the M7 verifier's linked-token set. No digits: the marker
# links no number.
WITHHELD_INPUT_VALUE = "withheld"

OutputLabel = Literal[
    "provider_retrieved",
    "system_calculated",
    "rule_produced",
    "llm_generated",
]

# RM-08 fact-kind distinction (schema + UI): provider fact vs derived
# vs project rule vs user assumption vs explanation. Derived from the
# output label unless explicitly a user assumption.
FACT_KIND_BY_OUTPUT_LABEL: dict[str, FactKind] = {
    "provider_retrieved": "provider_fact",
    "system_calculated": "derived",
    "rule_produced": "project_rule",
    "llm_generated": "explanation",
}


class Evidence(BaseModel):
    """Provenance record attached to every displayed value, finding, or statement (FR-9)."""

    model_config = STRICT_FROZEN_CONFIG

    # Generous caps bound nested verify payloads (caller-supplied
    # evidence) without rejecting real provenance records.
    source: str = Field(
        min_length=1, max_length=1_000, description="Provider or filing source, e.g. SEC EDGAR."
    )
    filing_or_field: str = Field(
        min_length=1, max_length=1_000, description="Filing ID, table, or field reference."
    )
    formula: str = Field(
        min_length=1, max_length=10_000, description="Formula expression or 'provider value'."
    )
    inputs: dict[str, str] = Field(
        default_factory=dict, description="Input names mapped to stringified Decimal/period values."
    )
    timestamp: UtcDatetime = Field(description="Timezone-aware UTC time when evidence was built.")
    version: str = Field(
        min_length=1, max_length=256, description="Formula, rule, or threshold version."
    )
    result: str = Field(
        min_length=1, max_length=10_000, description="Result value supported by this evidence."
    )
    output_label: OutputLabel = Field(
        description="FR-9 classification: provider, calculated, rule, or LLM text."
    )
    contract_version: str = Field(default="1.0.0", min_length=1)
    fact_kind: FactKind | None = Field(
        default=None,
        description="RM-08 fact kind; derived from output_label when omitted.",
    )
    source_url: str = Field(
        default="",
        max_length=2_000,
        description="Verified permitted source link, or empty when unresolved.",
    )
    link_status: str = Field(
        default="",
        max_length=64,
        description="verified_url | filing_index | unresolved | empty.",
    )
    link_reason: str = Field(
        default="",
        max_length=1_000,
        description="Plain reason no source link is shown; never a guessed link.",
    )

    @model_validator(mode="after")
    def _fact_kind(self) -> "Evidence":
        expected = FACT_KIND_BY_OUTPUT_LABEL[self.output_label]
        if self.fact_kind is None:
            object.__setattr__(self, "fact_kind", expected)
        elif self.fact_kind != expected and self.fact_kind != "user_assumption":
            raise ValueError("fact_kind must agree with output_label (or be user_assumption)")
        return self

    @field_validator("inputs")
    @classmethod
    def _redact_raw_close_input(cls, value: dict[str, str]) -> dict[str, str]:
        """Redact any raw share-price input value (D99, defence in depth).

        Provenance keys (``share_price_provider`` and friends) are not
        prices and pass through untouched; only a key that is exactly
        ``share_price`` (optionally period-prefixed) is withheld.
        Entry count and key/value lengths are capped (generously) so a
        caller-supplied evidence record cannot carry an unbounded map.
        """
        if len(value) > 256:
            raise ValueError("evidence inputs are capped at 256 entries")
        for key, item in value.items():
            if len(key) > 256 or len(item) > 10_000:
                raise ValueError("evidence input keys/values exceed the length cap")
        return {
            key: (
                WITHHELD_INPUT_VALUE
                if key == "share_price" or key.endswith(".share_price")
                else item
            )
            for key, item in value.items()
        }


class AnalysisSnapshot(BaseModel):
    """Immutable snapshot of a completed company analysis (FR-9, M6)."""

    model_config = STRICT_FROZEN_CONFIG

    snapshot_id: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    created_at: UtcDatetime
    schema_version: str = Field(default="1.0.0", min_length=1)
    contract_version: str = Field(default="1.0.0", min_length=1)
    evidence_records: list[Evidence] = Field(default_factory=list)
