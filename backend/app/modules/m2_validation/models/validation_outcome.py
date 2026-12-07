"""M2 validation outcome ORM models (`validation_runs`, `record_validation_statuses`, FR-3)."""

from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ValidationRunRow(Base):
    """Persisted company-level DataQualityReport produced by M2 validation."""

    __tablename__ = "validation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    flags_count: Mapped[int] = mapped_column(Integer, nullable=False)
    report_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    validated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )


class RecordValidationStatusRow(Base):
    """Fail-closed per-record validation status queried by M3+ before consuming rows."""

    __tablename__ = "record_validation_statuses"
    __table_args__ = (
        UniqueConstraint(
            "record_type",
            "record_id",
            name="uq_record_validation_type_id",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("validation_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    record_type: Mapped[str] = mapped_column(String(32), nullable=False)
    record_id: Mapped[str] = mapped_column(String(160), nullable=False)
    is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    flags_json: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False, default=list)
    validated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
