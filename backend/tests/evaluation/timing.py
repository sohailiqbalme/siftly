# m10_evaluation — the timing harness for NFR-2 (R-02).
#
# One file, one job: measure how long things take, the same way every
# time. The conditions are recorded with the numbers — a timing without
# its conditions is not a measurement. Percentiles, not one lucky run:
# the assistant bar is a 90th percentile, the report and analysis bars
# are maxima.

import platform
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class RunConditions:
    """The conditions a timing run was made under (stated in the report)."""

    machine: str
    database: str
    data_state: str
    report_runs: int
    analysis_runs: int
    assistant_runs: int


@dataclass(frozen=True)
class TimingSummary:
    """One measured operation: every run, plus the summary statistics (seconds)."""

    operation: str
    runs: tuple[float, ...]
    target_seconds: float
    percentile_bar: float = 100.0

    @property
    def minimum(self) -> float:
        """The fastest run."""
        return min(self.runs)

    @property
    def median(self) -> float:
        """The middle run."""
        return statistics.median(self.runs)

    @property
    def maximum(self) -> float:
        """The slowest run."""
        return max(self.runs)

    @property
    def percentile(self) -> float:
        """The percentile the bar is judged at (p90 for the assistant)."""
        ordered = sorted(self.runs)
        index = max(0, min(len(ordered) - 1, int(len(ordered) * self.percentile_bar / 100)))
        return ordered[index]

    @property
    def passes(self) -> bool:
        """True when the judged value is within the target."""
        return self.percentile <= self.target_seconds


def measure(
    operation: str, target_seconds: float, runs: int, fn: Callable[[], None]
) -> TimingSummary:
    """Run `fn` `runs` times and summarise the wall-clock durations."""
    durations: list[float] = []
    for _ in range(runs):
        started = time.perf_counter()
        fn()
        durations.append(time.perf_counter() - started)
    return TimingSummary(
        operation=operation,
        runs=tuple(durations),
        target_seconds=target_seconds,
    )


def describe_this_machine() -> str:
    """A short machine description for the run conditions."""
    return (
        f"{platform.system()} {platform.release()} "
        f"({platform.machine()}, Python {platform.python_version()})"
    )


# The conditions are filled in by the measurement test (database path and
# data state are only known once the fixture has run).
CONDITIONS_TEMPLATE = RunConditions(
    machine=describe_this_machine(),
    database="SQLite file database (Alembic-migrated, per-test tmp_path)",
    data_state=(
        "six seeded golden companies (AAPL, MSFT, NVDA, GOOGL, JNJ, JPM), "
        "validated, metrics calculated, risk evaluated, reports built; "
        "in-process TestClient (no real network)"
    ),
    report_runs=10,
    analysis_runs=5,
    assistant_runs=10,
)
