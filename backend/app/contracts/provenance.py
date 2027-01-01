"""Typed provenance contracts (RM-08, FR-9): Source/Locator/Observation/
Transformation/Calculation/Claim, frozen into every new report snapshot.

Design rules:
- Unknown is explicit, never guessed: ``provenance_state="unknown"``
  requires a reason and forbids presenting invented publisher/URL/etc.
  Legacy snapshots (stored before RM-08) have no frozen provenance at
  all; exporters must surface that as explicit unknown and must NOT
  backfill it from live rows (AUD-023 zero-live-join).
- Supersession is a chain, not an overwrite: a correction/restatement
  is a new versioned entity whose ``supersedes_*_id`` points at the
  retained predecessor.
- Integrity: sources and the frozen snapshot carry a SHA-256 hash over
  their canonical JSON (hash field excluded); a present hash that does
  not recompute is rejected at the contract boundary.
- Fact kind separates provider facts from derived values, project
  rules, user assumptions and explanations, in schema and UI.
"""

import hashlib
import json
from datetime import date
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, model_validator

from app.contracts.value_types import STRICT_FROZEN_CONFIG, UtcDatetime

PROVENANCE_CONTRACT_VERSION = "1.0.0"

FactKind = Literal[
    "provider_fact",
    "derived",
    "project_rule",
    "user_assumption",
    "explanation",
]
ProvenanceState = Literal["known", "unknown"]
ValidationState = Literal["valid", "invalid", "unvalidated", "unknown"]
DisplayRights = Literal["display_allowed", "non_display", "unknown"]


def _canonical_hash(payload: dict[str, object]) -> str:
    """SHA-256 over canonical JSON (sorted keys, compact separators)."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _check_hash(model: BaseModel, integrity_hash: str) -> None:
    if not integrity_hash:
        return
    payload = model.model_dump(mode="json")
    payload.pop("integrity_hash", None)
    if _canonical_hash(payload) != integrity_hash:
        raise ValueError("integrity_hash does not match the frozen content")


def compute_integrity_hash(model: BaseModel) -> str:
    """Hash a provenance entity/snapshot with its hash field excluded."""
    payload = model.model_dump(mode="json")
    payload.pop("integrity_hash", None)
    return _canonical_hash(payload)


class SourceEntity(BaseModel):
    """One versioned source document/feed a figure came from."""

    model_config = STRICT_FROZEN_CONFIG

    source_id: str = Field(min_length=1, max_length=256)
    provenance_state: ProvenanceState = "known"
    unknown_reason: str = ""
    publisher: str = ""
    title: str = ""
    document_id: str = ""
    canonical_url: str = ""
    # verified_url | filing_index | unresolved (defaults for old snapshots)
    link_status: str = ""
    link_reason: str = ""
    published_at: UtcDatetime | None = None
    retrieved_at: UtcDatetime | None = None
    license: str = "unknown"
    display_rights: DisplayRights = "unknown"
    version: int = Field(default=1, ge=1)
    supersedes_source_id: str | None = None
    integrity_hash: str = ""
    contract_version: str = Field(default=PROVENANCE_CONTRACT_VERSION, min_length=1)

    @model_validator(mode="after")
    def _validate(self) -> "SourceEntity":
        if self.provenance_state == "known":
            if not (self.publisher.strip() and self.title.strip() and self.document_id.strip()):
                raise ValueError("a known source needs publisher, title and document_id")
        elif not self.unknown_reason.strip():
            raise ValueError("an unknown source must state why it is unknown")
        if self.canonical_url:
            parsed = urlparse(self.canonical_url)
            if parsed.scheme != "https" or not parsed.netloc:
                raise ValueError("canonical_url must be an https URL when present")
        if self.supersedes_source_id == self.source_id:
            raise ValueError("a source cannot supersede itself")
        _check_hash(self, self.integrity_hash)
        return self


class Locator(BaseModel):
    """Exact place inside a source: page/table/section/concept/series."""

    model_config = STRICT_FROZEN_CONFIG

    locator_id: str = Field(min_length=1, max_length=256)
    source_id: str = Field(min_length=1, max_length=256)
    provenance_state: ProvenanceState = "known"
    unknown_reason: str = ""
    printed_page: int | None = Field(default=None, ge=1)
    pdf_page: int | None = Field(default=None, ge=1)
    table_id: str = ""
    section: str = ""
    xbrl_concept: str = ""
    accession_number: str = ""
    context_id: str = ""
    api_series_id: str = ""
    observation_date: date | None = None
    contract_version: str = Field(default=PROVENANCE_CONTRACT_VERSION, min_length=1)

    @model_validator(mode="after")
    def _validate(self) -> "Locator":
        located = any(
            (
                self.printed_page,
                self.pdf_page,
                self.table_id,
                self.section,
                self.xbrl_concept,
                self.accession_number,
                self.context_id,
                self.api_series_id,
                self.observation_date,
            )
        )
        if self.provenance_state == "known" and not located:
            raise ValueError("a known locator must locate something in its source")
        if self.provenance_state == "unknown" and not self.unknown_reason.strip():
            raise ValueError("an unknown locator must state why it is unknown")
        return self


class Observation(BaseModel):
    """One reported value exactly as observed, before any derivation."""

    model_config = STRICT_FROZEN_CONFIG

    observation_id: str = Field(min_length=1, max_length=256)
    company_id: str = Field(min_length=1, max_length=256)
    jurisdiction: str = "unknown"
    currency: str = "unknown"
    # Scale as reported ("units", "thousands", ...); "unknown" is explicit
    # when the source did not state it — never assumed to be units.
    scale: str = "unknown"
    original_value: str = Field(min_length=1, max_length=256)
    normalized_value: str = Field(min_length=1, max_length=256)
    precision: str = "unknown"
    unit: str = "unknown"
    validation_state: ValidationState = "unknown"
    fact_kind: FactKind = "provider_fact"
    source_id: str = ""
    locator_id: str = ""
    period_start: date | None = None
    period_end: date | None = None
    version: int = Field(default=1, ge=1)
    supersedes_observation_id: str | None = None
    contract_version: str = Field(default=PROVENANCE_CONTRACT_VERSION, min_length=1)

    @model_validator(mode="after")
    def _validate(self) -> "Observation":
        if self.period_start and self.period_end and self.period_start > self.period_end:
            raise ValueError("observation period_start must not be after period_end")
        if self.supersedes_observation_id == self.observation_id:
            raise ValueError("an observation cannot supersede itself")
        return self


class Transformation(BaseModel):
    """One deterministic step between observations and a calculation."""

    model_config = STRICT_FROZEN_CONFIG

    transformation_id: str = Field(min_length=1, max_length=256)
    kind: str = Field(min_length=1, max_length=256)
    description: str = Field(min_length=1, max_length=2_000)
    formula_id: str = ""
    formula_version: str = ""
    input_refs: list[str] = Field(default_factory=list)
    output_ref: str = ""
    contract_version: str = Field(default=PROVENANCE_CONTRACT_VERSION, min_length=1)


class Calculation(BaseModel):
    """One formula application with its substituted inputs frozen."""

    model_config = STRICT_FROZEN_CONFIG

    calculation_id: str = Field(min_length=1, max_length=256)
    formula_id: str = Field(min_length=1, max_length=256)
    formula_version: str = Field(min_length=1, max_length=256)
    expression: str = Field(min_length=1, max_length=10_000)
    substituted_inputs: dict[str, str] = Field(default_factory=dict)
    result: str = ""
    unit: str = ""
    fact_kind: FactKind = "derived"
    input_refs: list[str] = Field(default_factory=list)
    transformation_ids: list[str] = Field(default_factory=list)
    contract_version: str = Field(default=PROVENANCE_CONTRACT_VERSION, min_length=1)


class Claim(BaseModel):
    """One displayed statement bound to the calculation/observation behind it."""

    model_config = STRICT_FROZEN_CONFIG

    claim_id: str = Field(min_length=1, max_length=256)
    text: str = Field(min_length=1, max_length=2_000)
    fact_kind: FactKind
    calculation_id: str = ""
    observation_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    locator_ids: list[str] = Field(default_factory=list)
    contract_version: str = Field(default=PROVENANCE_CONTRACT_VERSION, min_length=1)

    @model_validator(mode="after")
    def _bound(self) -> "Claim":
        if self.fact_kind in ("derived", "project_rule") and not self.calculation_id:
            raise ValueError(f"a {self.fact_kind} claim must bind a calculation")
        if self.fact_kind == "provider_fact" and not self.observation_ids:
            raise ValueError("a provider_fact claim must bind an observation")
        if self.fact_kind == "explanation" and not (self.calculation_id or self.observation_ids):
            raise ValueError("an explanation claim must bind a calculation or observation")
        return self


class FrozenStatement(BaseModel):
    """One statement as frozen into the snapshot (all periods, incl. prior2)."""

    model_config = STRICT_FROZEN_CONFIG

    statement_id: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    filing_type: str = Field(min_length=1)
    filing_reference: str = Field(min_length=1)
    period_start: date | None = None
    period_end: date
    period_type: str = Field(min_length=1)
    filed_at: UtcDatetime
    acceptance_at: UtcDatetime | None = None
    retrieved_at: UtcDatetime | None = None
    provider: str = Field(min_length=1)
    jurisdiction: str = "unknown"
    currency: str = Field(min_length=1)
    version: int = Field(default=1, ge=1)
    supersedes_statement_id: str | None = None
    source_id: str = ""
    source_url: str = ""
    link_status: str = ""
    link_reason: str = ""
    item_sources: dict[str, str] = Field(default_factory=dict)
    validation_status: Literal["valid"] = "valid"


class FrozenCompany(BaseModel):
    """Company identity as frozen into the snapshot (no live join on export)."""

    model_config = STRICT_FROZEN_CONFIG

    company_id: str = Field(min_length=1)
    name: str = "unknown"
    sector: str = "unknown"
    market_code: str = "unknown"
    provenance_state: ProvenanceState = "unknown"
    unknown_reason: str = ""


class FrozenProvenance(BaseModel):
    """Everything an export needs, frozen at snapshot creation (AUD-023).

    ``provenance_state="unknown"`` is the explicit backfill for snapshots
    whose provenance cannot be proven (e.g. no statements were available
    when the report was assembled). It is never filled from live rows.
    """

    model_config = STRICT_FROZEN_CONFIG

    provenance_state: ProvenanceState = "unknown"
    unknown_reason: str = ""
    company: FrozenCompany | None = None
    statements: list[FrozenStatement] = Field(default_factory=list)
    sources: list[SourceEntity] = Field(default_factory=list)
    locators: list[Locator] = Field(default_factory=list)
    observations: list[Observation] = Field(default_factory=list)
    transformations: list[Transformation] = Field(default_factory=list)
    calculations: list[Calculation] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    # formula_id -> formula_version, and citation strings, frozen verbatim.
    formula_versions: dict[str, str] = Field(default_factory=dict)
    citations: list[str] = Field(default_factory=list)
    supersedes_snapshot_id: str | None = None
    integrity_hash: str = ""
    contract_version: str = Field(default=PROVENANCE_CONTRACT_VERSION, min_length=1)

    @model_validator(mode="after")
    def _validate(self) -> "FrozenProvenance":
        if self.provenance_state == "unknown" and not self.unknown_reason.strip():
            raise ValueError("unknown frozen provenance must state why")
        if self.provenance_state == "known" and not self.statements:
            raise ValueError("known frozen provenance must freeze its statement list")
        # Referential integrity inside the frozen graph.
        source_ids = {s.source_id for s in self.sources}
        locator_ids = {loc.locator_id for loc in self.locators}
        observation_ids = {o.observation_id for o in self.observations}
        calculation_ids = {c.calculation_id for c in self.calculations}
        for loc in self.locators:
            if loc.source_id not in source_ids:
                raise ValueError(f"locator {loc.locator_id} references a missing source")
        for obs in self.observations:
            if obs.source_id and obs.source_id not in source_ids:
                raise ValueError(f"observation {obs.observation_id} references a missing source")
            if obs.locator_id and obs.locator_id not in locator_ids:
                raise ValueError(f"observation {obs.observation_id} references a missing locator")
        for claim in self.claims:
            if claim.calculation_id and claim.calculation_id not in calculation_ids:
                raise ValueError(f"claim {claim.claim_id} references a missing calculation")
            if any(ref not in observation_ids for ref in claim.observation_ids):
                raise ValueError(f"claim {claim.claim_id} references a missing observation")
        _check_hash(self, self.integrity_hash)
        return self


def unknown_provenance(reason: str, company: FrozenCompany | None = None) -> FrozenProvenance:
    """Explicit-unknown frozen provenance (the only honest backfill)."""
    frozen = FrozenProvenance(provenance_state="unknown", unknown_reason=reason, company=company)
    return frozen.model_copy(update={"integrity_hash": compute_integrity_hash(frozen)})


def seal_provenance(frozen: FrozenProvenance) -> FrozenProvenance:
    """Return a copy carrying its integrity hash."""
    unsealed = frozen.model_copy(update={"integrity_hash": ""})
    return unsealed.model_copy(update={"integrity_hash": compute_integrity_hash(unsealed)})
