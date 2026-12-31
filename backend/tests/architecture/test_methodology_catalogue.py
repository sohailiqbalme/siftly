"""Methodology catalogue CI gate (Phase 04): missing/orphan/drift checks.

The checker itself lives in scripts/check_methodology_catalogue.py so CI
and `make methodology-check` run exactly what these tests run. Negative
cases mutate a copy of the repo files the checker reads, proving each
failure mode actually fails instead of passing vacuously.
"""

import importlib.util
import shutil
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

pytestmark = pytest.mark.invariant

REPO_ROOT = Path(__file__).resolve().parents[3]
CHECKER_FILES = (
    "config/methodology_catalogue.yaml",
    "config/metrics.yaml",
    "config/risk_rules.yaml",
    "config/peers.yaml",
    "docs/04-specs/formulas.md",
    "docs/04-specs/risk-rules.md",
    "docs/methodology/formula-catalogue.md",
    "docs/methodology/methodology-reference-mapping.md",
    "packages/i18n/src/en.json",
    "packages/i18n/src/ur.json",
    "backend/app/modules/m6_evidence/domain/report_sections.py",
)


def _checker() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "check_methodology_catalogue", REPO_ROOT / "scripts/check_methodology_catalogue.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _copy_tree(tmp_path: Path) -> Path:
    for rel in CHECKER_FILES:
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO_ROOT / rel, dest)
    # Mapped test files only need to exist for the checker.
    catalogue = yaml.safe_load(
        (REPO_ROOT / "config/methodology_catalogue.yaml").read_text(encoding="utf-8")
    )
    for record in catalogue["formulas"] + catalogue["risk_rules"]:
        for rel in record["test_mapping"]:
            dest = tmp_path / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.touch()
    return tmp_path


def _mutate_catalogue(root: Path, mutate: Callable[[dict[str, Any]], None]) -> None:
    path = root / "config/methodology_catalogue.yaml"
    catalogue = yaml.safe_load(path.read_text(encoding="utf-8"))
    mutate(catalogue)
    path.write_text(yaml.safe_dump(catalogue, allow_unicode=True), encoding="utf-8")


def test_catalogue_in_sync_with_config_docs_and_tests() -> None:
    assert _checker().check(REPO_ROOT) == []


def test_missing_formula_mapping_fails(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    _mutate_catalogue(root, lambda c: c["formulas"].pop(0))
    assert any("missing formula" in p for p in _checker().check(root))


def test_orphan_reference_fails(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)

    def add_orphan(catalogue: dict[str, Any]) -> None:
        catalogue["references"].append(
            {"id": "REF-ORPHAN", "status": "verified", "doi": "10.0/x", "page": "1-2"}
        )

    _mutate_catalogue(root, add_orphan)
    assert any("orphan reference" in p for p in _checker().check(root))


def test_version_drift_fails(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    _mutate_catalogue(root, lambda c: c.update(formula_version="9.9.9"))
    assert any("formula_version drifts" in p for p in _checker().check(root))


def test_invented_book_page_fails(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)

    def invent_page(catalogue: dict[str, Any]) -> None:
        for ref in catalogue["references"]:
            if ref["id"] == "REF-GRAHAM-DODD":
                ref["page"] = "123"

    _mutate_catalogue(root, invent_page)
    assert any("never invent" in p for p in _checker().check(root))


def test_wrong_worked_example_fails(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)

    def break_example(catalogue: dict[str, Any]) -> None:
        catalogue["formulas"][0]["worked_example"]["result"] = "0.5"

    _mutate_catalogue(root, break_example)
    assert any("worked example" in p for p in _checker().check(root))


def test_threshold_drift_fails(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)

    def drift(catalogue: dict[str, Any]) -> None:
        catalogue["risk_rules"][0]["thresholds"]["min_current_ratio"] = 9.9

    _mutate_catalogue(root, drift)
    assert any("thresholds drift" in p for p in _checker().check(root))


def test_unpaginated_reference_without_stable_link_fails(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)

    def drop_link(catalogue: dict[str, Any]) -> None:
        for ref in catalogue["references"]:
            if ref["id"] == "REF-SEC":
                ref["stable_link"] = None

    _mutate_catalogue(root, drop_link)
    assert any("stable https link" in p for p in _checker().check(root))


def test_unpaginated_reference_with_invented_page_fails(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)

    def invent_page(catalogue: dict[str, Any]) -> None:
        for ref in catalogue["references"]:
            if ref["id"] == "REF-FASB-CON8":
                ref["page"] = "12"

    _mutate_catalogue(root, invent_page)
    assert any("never invent" in p for p in _checker().check(root))
