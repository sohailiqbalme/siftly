# Recovery measurement (P10-016/P10-017): disposable-database backup,
# restore and migration rollback, timed, with row-count verification.
# Postgres is measured only when its binaries exist; otherwise the
# exact blocker is asserted as recorded, never dressed as a pass.

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "measure_recovery.py"


def _load_measure() -> object:
    spec = importlib.util.spec_from_file_location("measure_recovery", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["measure_recovery"] = module
    spec.loader.exec_module(module)
    return module


def test_backup_restore_and_migration_rollback_measured() -> None:
    """Backup/restore round-trip and head->base->head rollback verify."""
    module = _load_measure()
    result = module.measure()  # type: ignore[attr-defined]
    assert result["row_counts_match"] is True
    assert result["tables"] == result["tables_after_reupgrade"] >= 20
    assert result["backup_bytes"] > 0
    for key in (
        "upgrade_head_seconds",
        "backup_seconds",
        "restore_seconds",
        "rollback_to_base_seconds",
        "reupgrade_head_seconds",
    ):
        assert isinstance(result[key], float) and result[key] >= 0
    blocker = result["postgres_blocker"]
    assert blocker is None or "Postgres binaries missing" in str(blocker)
