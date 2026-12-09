"""Structured company analysis report contract (FR-10, M6)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.contracts.canonical import DataQualityReport
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison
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
                raise ValueError(
                    "An unavailable data-quality section must explain why in reason"
                )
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
