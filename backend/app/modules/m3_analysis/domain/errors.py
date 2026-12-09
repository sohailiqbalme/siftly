# m3_analysis — metric unavailability: a formula that cannot produce a value.

from app.contracts.metrics import MetricStatus


class AnalysisDomainError(Exception):
    """Typed domain error raised by M3 analysis workflows (FR-24.1)."""

    def __init__(self, code: str, status_code: int = 400) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


class MetricUnavailable(ValueError):
    """Raised by a formula when it cannot produce a value (FR-4, fail closed)."""

    def __init__(self, status: MetricStatus, reason: str) -> None:
        """Record whether the metric does not apply or lacks data, and why."""
        super().__init__(reason)
        self.status = status
        self.reason = reason
