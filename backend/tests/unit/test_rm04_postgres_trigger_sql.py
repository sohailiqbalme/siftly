"""Regression guard for the 0013 Postgres immutability trigger function.

Found 2026-12-24 on disposable PostgreSQL 18.7 (see
docs/remediation/closure-postgres.md): one trigger function serves ten
immutable tables, and PL/pgSQL resolves ``OLD.<column>`` record fields
even when the ``TG_TABLE_NAME`` guard does not match. The original
``OLD.created_by_user_id`` / ``OLD.supersedes_id`` conditions therefore
raised ``UndefinedColumn: record "old" has no field ...`` on every
UPDATE/DELETE of the other immutable tables instead of the intended
immutability exception (mutations were still blocked, fail-closed).

SQLite cannot execute the trigger, so this test pins the SQL shape:
table-specific columns must be read through ``to_jsonb`` accessors,
never as bare record fields. The live behaviour is verified on
Postgres by the closure matrix, not claimed from this test.
"""

import importlib.util
import re
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.unit

MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "alembic"
    / "versions"
    / "0013_rm04_integrity_versioning.py"
)


def _load_migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0013", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_trigger_function_never_reads_bare_record_fields() -> None:
    """No OLD.<col>/NEW.<col> access: it breaks on tables lacking the column."""
    sql = _load_migration()._TRIGGER_FUNCTION
    # Strip SQL comments: the explanatory comment names the old defect.
    code = re.sub(r"--[^\n]*", "", sql)
    assert not re.search(r"\b(?:OLD|NEW)\.\w+", code), (
        "bare OLD./NEW. field access in the shared trigger function raises "
        "UndefinedColumn on immutable tables without that column; read "
        "table-specific columns via to_jsonb(OLD) ->> '<column>' instead"
    )


def test_trigger_function_allows_only_the_two_set_null_actions() -> None:
    """Both referential SET NULL allowances survive, via to_jsonb accessors."""
    sql = _load_migration()._TRIGGER_FUNCTION
    assert "to_jsonb(OLD) ->> 'created_by_user_id'" in sql
    assert "to_jsonb(NEW) ->> 'created_by_user_id'" in sql
    assert "to_jsonb(OLD) ->> 'supersedes_id'" in sql
    assert "to_jsonb(NEW) ->> 'supersedes_id'" in sql
    assert "aidss.immutable_bypass" in sql
    assert "is immutable" in sql
