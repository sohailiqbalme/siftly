"""Evidence bundle export contract (FR-9, FR-10, FR-22, M6; night run T7).

One bundle is the portable, self-describing export of one persisted
report snapshot (the saved analysis): every figure with its formula id
and version, every input with its source filing, period and filed
date, the rule findings with their threshold version, the validation
results and the data-quality report. Decimal values travel as strings
so the bundle is exact and recomputable (`scripts/recompute_from_bundle.py`).

D99 non-display position: the raw close is never in a bundle. A price
metric carries the calculated figure plus the price labelling only
(provider, trade/as-of date, currency, adjustment basis); its
``share_price`` input value is the non-numeric marker ``"withheld"``,
enforced here at the contract boundary so no builder bug can leak it.

The bundle carries no user data: report snapshots are company-level,
and the export endpoint requires login (the saved-analysis rule) but
never writes the requesting user into the file.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.contracts.canonical import DataQualityReport
from app.contracts.evidence import WITHHELD_INPUT_VALUE, OutputLabel
from app.contracts.peers import PeerComparison
from app.contracts.provenance import FactKind, FrozenProvenance, ProvenanceState
from app.contracts.report import ProvenanceGap, ReportSection, SectionStatus
from app.contracts.value_types import STRICT_FROZEN_CONFIG, UtcDatetime

BUNDLE_VERSION = "1.0.0"

InputRole = Literal["current", "prior", "prior2", "price"]


class BundleInput(BaseModel):
    """One formula input with the filing it came from (FR-9)."""

    model_config = STRICT_FROZEN_CONFIG

    name: str = Field(min_length=1)
    # Decimal rendered as a string, or "withheld" for the raw close.
    # Empty is allowed: some rule evidence inputs are honestly empty.
    value: str = ""
    role: InputRole
    source_filing: str = ""
    period_end: date | None = None
    filed_at: UtcDatetime | None = None
    provider: str = ""
    # Exact source concept the line was reported under, when recorded.
    source_concept: str = ""
    fact_kind: FactKind = "provider_fact"
    # "unknown" = legacy snapshot: filed date/statement list were never
    # frozen, so they stay honestly unknown instead of a live join.
    provenance_state: ProvenanceState = "unknown"
    source_url: str = ""
    link_status: str = ""
    link_reason: str = ""

    @model_validator(mode="after")
    def _withhold_raw_close(self) -> "BundleInput":
        """A share_price input may only ever carry the withheld marker."""
        if self.name == "share_price" and self.value != WITHHELD_INPUT_VALUE:
            raise ValueError("share_price input must be withheld (D99 non-display)")
        return self


class PriceProvenance(BaseModel):
    """Price labelling for a price metric: as-of/provider only, no close."""

    model_config = STRICT_FROZEN_CONFIG

    provider: str = Field(min_length=1)
    trade_date: date
    currency: str = ""
    adjustment: str = ""
    retrieved_at: UtcDatetime | None = None
    exchange_mic: str = ""
    market_code: str = ""


class BundleEvidence(BaseModel):
    """The Evidence record summary carried beside one exported figure."""

    model_config = STRICT_FROZEN_CONFIG

    source: str = Field(min_length=1)
    filing_or_field: str = Field(min_length=1)
    formula: str = Field(min_length=1)
    timestamp: UtcDatetime
    version: str = Field(min_length=1)
    result: str = Field(min_length=1)
    output_label: OutputLabel
    fact_kind: FactKind = "derived"


class BundleMetric(BaseModel):
    """One exported metric figure: value, formula, inputs, provenance."""

    model_config = STRICT_FROZEN_CONFIG

    figure_id: str = Field(min_length=1)
    metric_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    period_end: date
    status: Literal["computed", "not_applicable", "insufficient_data"]
    value: str | None = None
    unit: str = ""
    reason: str = ""
    formula: str = Field(min_length=1)
    formula_version: str = Field(min_length=1)
    previous_value: str | None = None
    change: str | None = None
    direction: Literal["up", "down", "flat"] | None = None
    inputs: list[BundleInput] = Field(default_factory=list)
    fact_kind: FactKind = "derived"
    price_provenance: PriceProvenance | None = None
    evidence: BundleEvidence

    @model_validator(mode="after")
    def _status_and_value(self) -> "BundleMetric":
        """Computed carries a value; unavailable carries a reason, no value."""
        if self.status == "computed" and self.value is None:
            raise ValueError("computed BundleMetric must carry a value")
        if self.status != "computed" and self.value is not None:
            raise ValueError("unavailable BundleMetric must have value=None")
        return self


class BundleFinding(BaseModel):
    """One exported rule finding with its threshold version (FR-5)."""

    model_config = STRICT_FROZEN_CONFIG

    figure_id: str = Field(min_length=1)
    finding_id: str = Field(min_length=1)
    rule_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    period_end: date
    label: Literal["risk_finding", "neutral_observation"]
    triggered: bool
    threshold_version: str = Field(min_length=1)
    affected_periods: list[date] = Field(default_factory=list)
    reason: str = Field(min_length=1)
    inputs: list[BundleInput] = Field(default_factory=list)
    fact_kind: FactKind = "project_rule"
    evidence: BundleEvidence


class BundleStatement(BaseModel):
    """One validated statement the exported figures were built from."""

    model_config = STRICT_FROZEN_CONFIG

    statement_id: str = Field(min_length=1)
    filing_type: str = Field(min_length=1)
    filing_reference: str = Field(min_length=1)
    period_end: date
    period_type: str = Field(min_length=1)
    filed_at: UtcDatetime
    provider: str = Field(min_length=1)
    currency: str = Field(min_length=1)
    validation_status: Literal["valid"] = "valid"
    # Frozen supersession lineage (RM-08); defaults for old bundles.
    version: int = Field(default=1, ge=1)
    supersedes_statement_id: str | None = None
    jurisdiction: str = "unknown"
    source_id: str = ""
    source_url: str = ""
    link_status: str = ""
    link_reason: str = ""


class BundleValidation(BaseModel):
    """Validation results + data-quality report as stored in the snapshot."""

    model_config = STRICT_FROZEN_CONFIG

    status: SectionStatus
    reason: str = ""
    data_quality: DataQualityReport | None = None
    provenance_complete: bool = True
    provenance_gaps: list[ProvenanceGap] = Field(default_factory=list)
    statements: list[BundleStatement] = Field(default_factory=list)


class BundleCompany(BaseModel):
    """The company the snapshot analyses (no user data, ever)."""

    model_config = STRICT_FROZEN_CONFIG

    company_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    sector: str = Field(min_length=1)
    market_code: str = Field(min_length=1)


class EvidenceBundle(BaseModel):
    """Portable export of one persisted report snapshot (saved analysis)."""

    model_config = STRICT_FROZEN_CONFIG

    bundle_version: str = Field(default=BUNDLE_VERSION, min_length=1)
    exported_at: UtcDatetime
    report_id: str = Field(min_length=1)
    snapshot_id: str = Field(min_length=1)
    report_created_at: UtcDatetime
    company: BundleCompany
    metrics_status: SectionStatus
    metrics_reason: str = ""
    metrics: list[BundleMetric] = Field(default_factory=list)
    findings_status: SectionStatus
    findings_reason: str = ""
    findings: list[BundleFinding] = Field(default_factory=list)
    peers_status: SectionStatus
    peers_reason: str = ""
    peers: PeerComparison | None = None
    validation: BundleValidation
    # Phase 06: the 23 sections + freshness/quality + custom period,
    # frozen from the originating snapshot (defaults for old bundles).
    sections: list[ReportSection] = Field(default_factory=list)
    period_start: date | None = None
    period_end: date | None = None
    freshness_as_of: date | None = None
    freshness_note: str = ""
    quality_note: str = ""
    # Machine-readable notices, never advice: educational use only, and
    # the raw close is withheld under the provider non-display terms.
    notices: list[str] = Field(
        default_factory=lambda: [
            "educational_only_no_advice",
            "raw_close_withheld_non_display",
            "psx_data_not_licensed_not_available",
            "no_ranking_or_best_company",
        ]
    )
    contract_version: str = Field(default="1.0.0", min_length=1)
    # RM-08: the frozen typed provenance graph, or explicit unknown for
    # legacy snapshots. Export reads this only — zero live join.
    provenance_state: ProvenanceState = "unknown"
    provenance_unknown_reason: str = ""
    integrity_hash: str = ""
    provenance: FrozenProvenance | None = None
