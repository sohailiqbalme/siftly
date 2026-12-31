"""Structured company analysis report contract (FR-10, M6)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.contracts.canonical import DataQualityReport
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison
from app.contracts.provenance import FrozenProvenance
from app.contracts.risk import RiskFinding
from app.contracts.value_types import STRICT_FROZEN_CONFIG, StrictDecimal, UtcDatetime

SectionStatus = Literal["available", "not_available"]


class ProvenanceGap(BaseModel):
    """One significant figure whose provenance is missing or incomplete (FR-9)."""

    model_config = STRICT_FROZEN_CONFIG

    figure_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class ChartSeries(BaseModel):
    """Chart-ready series for one metric: periods, values and labels (FR-10)."""

    model_config = STRICT_FROZEN_CONFIG

    metric_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    unit: str = ""
    # Period identity: one series is one identity, never a mix of
    # annual/quarterly/cumulative spans (Phase 05/06). None only for
    # legacy rows whose identity could not be proven.
    period_type: str | None = None
    duration_kind: str | None = None
    formula_version: str = ""
    periods: list[date] = Field(default_factory=list)
    values: list[StrictDecimal | None] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_series_lengths(self) -> "ChartSeries":
        """Periods, values and labels must line up one-to-one."""
        if not len(self.periods) == len(self.values) == len(self.labels):
            raise ValueError("ChartSeries periods, values and labels must have equal lengths")
        return self


class MetricsSection(BaseModel):
    """Report metrics table with trends, in catalogue order (FR-10)."""

    model_config = STRICT_FROZEN_CONFIG

    status: SectionStatus
    reason: str = ""
    results: list[MetricResult] = Field(default_factory=list)
    chart_series: list[ChartSeries] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_section_content(self) -> "MetricsSection":
        """An available section carries rows; an unavailable one explains why."""
        if self.status == "available" and not self.results:
            raise ValueError("An available metrics section must carry metric results")
        if self.status == "not_available":
            if self.results or self.chart_series:
                raise ValueError("An unavailable metrics section must carry no rows")
            if not self.reason.strip():
                raise ValueError("An unavailable metrics section must explain why in reason")
        return self


class FindingsSection(BaseModel):
    """Report risk-findings table (FR-10)."""

    model_config = STRICT_FROZEN_CONFIG

    status: SectionStatus
    reason: str = ""
    findings: list[RiskFinding] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_section_content(self) -> "FindingsSection":
        """An available section carries rows; an unavailable one explains why."""
        if self.status == "available" and not self.findings:
            raise ValueError("An available findings section must carry findings")
        if self.status == "not_available":
            if self.findings:
                raise ValueError("An unavailable findings section must carry no rows")
            if not self.reason.strip():
                raise ValueError("An unavailable findings section must explain why in reason")
        return self


class PeerSection(BaseModel):
    """Report peer-comparison table: median and range only (FR-10)."""

    model_config = STRICT_FROZEN_CONFIG

    status: SectionStatus
    reason: str = ""
    comparison: PeerComparison | None = None

    @model_validator(mode="after")
    def validate_section_content(self) -> "PeerSection":
        """An available section carries a comparison; an unavailable one explains why."""
        if self.status == "available" and self.comparison is None:
            raise ValueError("An available peer section must carry a comparison")
        if self.status == "not_available":
            if self.comparison is not None:
                raise ValueError("An unavailable peer section must carry no comparison")
            if not self.reason.strip():
                raise ValueError("An unavailable peer section must explain why in reason")
        return self


class DataQualitySection(BaseModel):
    """Report data-quality information, including provenance gaps (FR-9, FR-10)."""

    model_config = STRICT_FROZEN_CONFIG

    status: SectionStatus
    reason: str = ""
    report: DataQualityReport | None = None
    provenance_gaps: list[ProvenanceGap] = Field(default_factory=list)
    provenance_complete: bool = True

    @model_validator(mode="after")
    def validate_section_content(self) -> "DataQualitySection":
        """Completeness must agree with the gap list; availability needs a report."""
        if self.provenance_complete != (not self.provenance_gaps):
            raise ValueError("provenance_complete must be False exactly when gaps are listed")
        if self.status == "available" and self.report is None:
            raise ValueError("An available data-quality section must carry a validation report")
        if self.status == "not_available":
            if self.report is not None:
                raise ValueError("An unavailable data-quality section must carry no report")
            if not self.reason.strip():
                raise ValueError("An unavailable data-quality section must explain why in reason")
        return self


SectionKind = Literal["fact", "scenario", "explanation", "limitation", "methodology", "reference"]


class ReportSection(BaseModel):
    """One of the 23 report sections (Phase 06), evidence or honest absence.

    Every section is present in fixed order. An available section lists
    the figure ids and evidence references behind it; an unavailable
    section explains what source is missing and carries no figures.
    `kind` separates observed facts from scenarios/explanations so a
    scenario can never be read as a reported fact. Titles carry EN+UR
    for exports; the web/mobile UI localises by `section_id`.
    """

    model_config = STRICT_FROZEN_CONFIG

    section_id: str = Field(min_length=1)
    title_en: str = Field(min_length=1)
    title_ur: str = Field(min_length=1)
    kind: SectionKind
    status: SectionStatus
    reason: str = ""
    summary: str = ""
    figure_ids: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    freshness_as_of: date | None = None

    @model_validator(mode="after")
    def validate_section_content(self) -> "ReportSection":
        """Unavailable explains why and carries no figures."""
        if self.status == "not_available":
            if self.figure_ids:
                raise ValueError("An unavailable report section must carry no figures")
            if not self.reason.strip():
                raise ValueError("An unavailable report section must explain why in reason")
        return self


class CompanyReport(BaseModel):
    """Structured company analysis report, sections in fixed order (FR-10)."""

    model_config = STRICT_FROZEN_CONFIG

    report_id: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    created_at: UtcDatetime
    metrics: MetricsSection
    findings: FindingsSection
    peers: PeerSection
    data_quality: DataQualitySection
    contract_version: str = Field(default="1.0.0", min_length=1)
    # Phase 06 extensions (defaults keep stored snapshots readable):
    # the 23 sections, company identity, custom period range, and
    # freshness/quality indicators frozen into the snapshot.
    sections: list[ReportSection] = Field(default_factory=list)
    company_name: str = ""
    sector: str = ""
    market_code: str = ""
    period_start: date | None = None
    period_end: date | None = None
    freshness_as_of: date | None = None
    freshness_note: str = ""
    quality_note: str = ""
    # RM-08: typed provenance frozen at assembly (all periods, formula
    # versions, lineage, citations, integrity hash). None only for
    # legacy snapshots stored before RM-08 — exporters surface that as
    # explicit unknown and never backfill from live rows (AUD-023).
    provenance: FrozenProvenance | None = None


class SavedReportSummary(BaseModel):
    """One saved immutable report snapshot, for historical selection."""

    model_config = STRICT_FROZEN_CONFIG

    report_id: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    created_at: UtcDatetime
    period_start: date | None = None
    period_end: date | None = None
    freshness_as_of: date | None = None


class ReportFigureChange(BaseModel):
    """One figure's change between two saved snapshots (exact values)."""

    model_config = STRICT_FROZEN_CONFIG

    figure_id: str = Field(min_length=1)
    earlier_value: str | None = None
    later_value: str | None = None
    change: str | None = None
    note: str = ""


class HistoricalReportComparison(BaseModel):
    """Exact agreement/difference between two saved report snapshots.

    Values are the frozen snapshot strings; a figure present in only
    one snapshot is listed with that note. This compares snapshots,
    it never recalculates or restates a figure.
    """

    model_config = STRICT_FROZEN_CONFIG

    company_id: str = Field(min_length=1)
    earlier_report_id: str = Field(min_length=1)
    later_report_id: str = Field(min_length=1)
    changes: list[ReportFigureChange] = Field(default_factory=list)
    unchanged_figure_count: int = 0
    contract_version: str = Field(default="1.0.0", min_length=1)
