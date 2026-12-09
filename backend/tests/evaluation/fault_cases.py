# m10_evaluation — the fault-test set for NFR-4 (R-04).
#
# One file, one job: the fault cases, nothing else. Each runnable case
# names the fault, the trigger, and the expected behaviour (a clear
# message or the fixed fallback, and nothing half-finished saved).
# Cases that cannot run on this VM are listed here too, as BLOCKED with
# the reason and the owner — a BLOCKED case is a correct result, never a
# skipped one. The measurement test runs every runnable case and asserts
# every BLOCKED case carries its reason and owner.

from dataclasses import dataclass


@dataclass(frozen=True)
class FaultCase:
    """One fault case: id, fault, trigger, expected behaviour, status."""

    case_id: str
    fault: str
    trigger: str
    expected: str
    status: str  # "runnable" or "blocked"
    blocked_reason: str = ""
    owner: str = ""


FAULT_CASES: tuple[FaultCase, ...] = (
    FaultCase(
        "F01",
        "Provider down (connection refused)",
        "SecEdgarClient with a transport that raises ConnectError",
        "AcquisitionDomainError provider_unavailable (503) after 3 attempts; "
        "no filing data saved",
        "runnable",
    ),
    FaultCase(
        "F02",
        "Provider returns 500 on every attempt",
        "SecEdgarClient with a transport that always returns 500",
        "AcquisitionDomainError provider_unavailable (503) after 3 attempts; "
        "no filing data saved",
        "runnable",
    ),
    FaultCase(
        "F03",
        "Invalid data (negative revenue statement)",
        "A company whose only statement has revenue -50 is validated, "
        "then calculated",
        "Validation fails (passed=False) with the record flagged; the "
        "invalid statement is refused by list_valid_statements; no metric "
        "is computed from it",
        "runnable",
    ),
    FaultCase(
        "F04",
        "Answer fails verification",
        "verify_statements with a tampered number; plus a normal ask "
        "checked through its saved history entry",
        "The whole answer switches to the deterministic fallback; the "
        "tampered value never appears in the answer text; only checked "
        "answers (llm_verified, deterministic_fallback, scope_declined) "
        "are ever saved",
        "runnable",
    ),
    FaultCase(
        "F05",
        "Unknown company analysed",
        "calculate_and_persist_metrics for a company id that does not exist",
        "AnalysisDomainError not_found (404); no snapshot or metric row "
        "is saved for that company",
        "runnable",
    ),
    FaultCase(
        "F06",
        "Provider fails twice, then succeeds (retry with a pause)",
        "get_with_retry with a transport returning 500, 500, then 200",
        "The call returns the 200 response after 3 attempts; the pause "
        "between attempts is the bounded backoff",
        "runnable",
    ),
    FaultCase(
        "F07",
        "Question asked for a company with no data",
        "ask_question for a company with no statements at all",
        "AssistantDomainError insufficient_data (422) with a clear "
        "message; no history entry is saved",
        "runnable",
    ),
    FaultCase(
        "F08",
        "Backups tested by restore",
        "Restore a backup into a fresh database and compare",
        "No backup/restore mechanism exists in the code, and no backup "
        "schedule is fixed (B13, TODO(supervisor)); nothing to restore",
        "blocked",
        "No backup code exists; backup schedule is TODO(supervisor) (B13).",
        "supervisor",
    ),
    FaultCase(
        "F09",
        "Broken release rolled back",
        "Roll back a bad release (git revert + alembic downgrade) and "
        "re-run the checks",
        "No release has ever been rolled back; the path is documented "
        "only (STATUS.md release process) and untested",
        "blocked",
        "No rollback has been run; needs a staging environment to try safely.",
        "supervisor",
    ),
    FaultCase(
        "F10",
        "Changes go to staging first, never straight to production",
        "Deploy to a staging environment before production",
        "No staging environment exists; there is no production deployment "
        "either — the system runs locally and in CI only",
        "blocked",
        "No staging or production environment exists yet.",
        "supervisor",
    ),
)
