"""M2 canonical ORM models package and immutability event registration."""

from sqlalchemy import event

from app.modules.m2_validation.domain.immutability import (
    block_immutable_delete,
    block_immutable_update,
)
from app.modules.m2_validation.models.analysis_snapshot import AnalysisSnapshotRow
from app.modules.m2_validation.models.company import CompanyRow, InstrumentRow
from app.modules.m2_validation.models.evidence_record import EvidenceRecordRow
from app.modules.m2_validation.models.financial_statement import FinancialStatementRow
from app.modules.m2_validation.models.market import ExchangeRow, MarketRow
from app.modules.m2_validation.models.metric_result import MetricResultRow
from app.modules.m2_validation.models.peer_comparison import PeerComparisonRow
from app.modules.m2_validation.models.price_bar import PriceBarRow
from app.modules.m2_validation.models.price_bar_revision import PriceBarRevisionRow
from app.modules.m2_validation.models.risk_finding import RiskFindingRow
from app.modules.m2_validation.models.validation_outcome import (
    RecordValidationStatusRow,
    ValidationRunRow,
)

for _immutable_model in (
    AnalysisSnapshotRow,
    EvidenceRecordRow,
    FinancialStatementRow,
    MetricResultRow,
    PeerComparisonRow,
    PriceBarRevisionRow,
    RiskFindingRow,
):
    event.listen(_immutable_model, "before_update", block_immutable_update)
    event.listen(_immutable_model, "before_delete", block_immutable_delete)

__all__ = [
    "AnalysisSnapshotRow",
    "CompanyRow",
    "EvidenceRecordRow",
    "ExchangeRow",
    "FinancialStatementRow",
    "InstrumentRow",
    "MarketRow",
    "MetricResultRow",
    "PeerComparisonRow",
    "PriceBarRevisionRow",
    "PriceBarRow",
    "RecordValidationStatusRow",
    "RiskFindingRow",
    "ValidationRunRow",
]
