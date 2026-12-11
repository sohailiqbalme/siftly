"""Architecture boundary tests: cross-module api.py-only imports, layout, and forbidden names."""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.invariant

REPO_ROOT = Path(__file__).resolve().parents[3]
MODULES_DIR = REPO_ROOT / "backend" / "app" / "modules"
BACKEND_APP_DIR = REPO_ROOT / "backend" / "app"
FORBIDDEN_NAMES = {"utils", "helpers", "misc", "common", "other"}
TEMPLATE_REQUIRED_ENTRIES = (
    "__init__.py",
    "api.py",
    "router.py",
    "schemas.py",
    "models.py",
    "repository.py",
    "domain",
    "adapters",
    "README.md",
)


def _module_name_for_file(file_path: Path, modules_root: Path) -> str:
    rel = file_path.relative_to(modules_root)
    return rel.parts[0]


def _dotted_package_for_file(file_path: Path, modules_root: Path) -> list[str]:
    rel = file_path.relative_to(modules_root)
    parts = ["app", "modules", *rel.parts[:-1]]
    if file_path.name == "__init__.py":
        return parts
    return parts


def _resolve_import_from(node: ast.ImportFrom, current_pkg: list[str]) -> list[str]:
    if node.level == 0:
        return node.module.split(".") if node.module else []
    trim = node.level - 1
    if trim > len(current_pkg):
        return []
    base = current_pkg[: len(current_pkg) - trim]
    if node.module:
        return [*base, *node.module.split(".")]
    return base


def find_cross_module_violations(modules_root: Path) -> list[str]:
    """Return violations where a module imports another module's internals."""
    violations: list[str] = []
    if not modules_root.exists():
        return violations

    for py_file in sorted(modules_root.rglob("*.py")):
        source_mod = _module_name_for_file(py_file, modules_root)
        current_pkg = _dotted_package_for_file(py_file, modules_root)
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))

        for node in ast.walk(tree):
            targets: list[tuple[list[str], int]] = []
            if isinstance(node, ast.Import):
                for alias in node.names:
                    targets.append((alias.name.split("."), node.lineno))
            elif isinstance(node, ast.ImportFrom):
                base_parts = _resolve_import_from(node, current_pkg)
                if base_parts == ["app", "modules"]:
                    for alias in node.names:
                        targets.append(([*base_parts, alias.name], node.lineno))
                elif base_parts:
                    targets.append((base_parts, node.lineno))

            for parts, lineno in targets:
                if len(parts) >= 3 and parts[0] == "app" and parts[1] == "modules":
                    target_mod = parts[2]
                    if target_mod == source_mod:
                        continue
                    if len(parts) != 4 or parts[3] != "api":
                        rel_path = py_file.relative_to(modules_root)
                        imported = ".".join(parts)
                        violations.append(
                            f"{rel_path}:{lineno} imports '{imported}' "
                            f"(only 'app.modules.{target_mod}.api' is allowed)"
                        )
    return violations


def find_forbidden_names(root_dir: Path) -> list[str]:
    """Return paths inside root_dir that use forbidden vague names (utils, helpers, misc, etc.)."""
    violations: list[str] = []
    if not root_dir.exists():
        return violations

    for path in sorted(root_dir.rglob("*")):
        if "__pycache__" in path.parts or "node_modules" in path.parts:
            continue
        stem = path.stem if path.is_file() else path.name
        if stem.lower() in FORBIDDEN_NAMES:
            violations.append(str(path.relative_to(root_dir)))
    return violations


def test_modules_import_only_api() -> None:
    """No module in backend/app/modules may import another module except via <module>.api."""
    violations = find_cross_module_violations(MODULES_DIR)
    assert not violations, "Cross-module boundary violations:\n" + "\n".join(violations)


def test_no_forbidden_vague_filenames_across_repo_sources() -> None:
    """No utils/helpers/misc/common/other files or folders exist in source roots."""
    source_roots = [
        BACKEND_APP_DIR,
        REPO_ROOT / "frontend" / "src",
        REPO_ROOT / "mobile" / "src",
        REPO_ROOT / "packages",
    ]
    violations: list[str] = []
    for root in source_roots:
        for rel in find_forbidden_names(root):
            violations.append(f"{root.relative_to(REPO_ROOT)}/{rel}")
    assert not violations, "Forbidden file/folder names found:\n" + "\n".join(violations)


def test_all_modules_follow_vertical_slice_layout() -> None:
    """Every module in backend/app/modules exposes the full vertical-slice layout."""
    module_dirs = [
        path
        for path in sorted(MODULES_DIR.iterdir())
        if path.is_dir() and path.name != "__pycache__"
    ]
    assert module_dirs, "Expected module directories under backend/app/modules"
    failures: list[str] = []
    for mod_dir in module_dirs:
        missing = [
            entry
            for entry in TEMPLATE_REQUIRED_ENTRIES
            if not (mod_dir / entry).exists()
            and not (entry == "models.py" and (mod_dir / "models" / "__init__.py").exists())
        ]
        if missing:
            failures.append(f"{mod_dir.name}: missing {missing}")
    assert not failures, "Vertical-slice layout violations:\n" + "\n".join(failures)


def test_frontend_and_mobile_features_mirror_each_other() -> None:
    """Feature folders are pinned exactly; web/mobile-only sets are recorded.

    The v6 web rebuild added web-only surfaces (landing, onboarding,
    companies, about, admin, system) whose mobile parity is phase two
    (decision D90), and mobile keeps its cover/more shell folders. The
    shared core must stay mirrored, and any new feature folder on either
    side must be added here consciously — never silently.
    """
    fe_features_dir = REPO_ROOT / "frontend" / "src" / "features"
    mob_features_dir = REPO_ROOT / "mobile" / "src" / "features"
    fe_features = sorted(p.name for p in fe_features_dir.iterdir() if p.is_dir())
    mob_features = sorted(p.name for p in mob_features_dir.iterdir() if p.is_dir())
    shared = [
        "analysis",
        "assistant",
        "auth",
        "company",
        "docs",
        "evidence",
        "learn",
        "legal",
        "market",
        "peers",
        "saved",
        "search",
        "settings",
        "shell",
        "sources",
    ]
    assert fe_features == sorted(
        [*shared, "about", "admin", "companies", "landing", "onboarding", "system"]
    )
    assert mob_features == sorted([*shared, "cover", "more"])


def test_boundary_checker_allows_valid_api_import(tmp_path: Path) -> None:
    """Checker allows cross-module import targeting <module>.api."""
    m1 = tmp_path / "m1_acquisition"
    m2 = tmp_path / "m2_validation"
    m1.mkdir()
    m2.mkdir()
    (m1 / "api.py").write_text("def fetch() -> None: pass\n", encoding="utf-8")
    (m2 / "domain").mkdir()
    (m2 / "domain" / "validate.py").write_text(
        "from app.modules.m1_acquisition.api import fetch\n", encoding="utf-8"
    )
    assert find_cross_module_violations(tmp_path) == []


def test_boundary_checker_rejects_internal_and_relative_imports(tmp_path: Path) -> None:
    """Checker catches direct, internal-module, and relative cross-module imports."""
    m1 = tmp_path / "m1_acquisition"
    m2 = tmp_path / "m2_validation"
    m1.mkdir()
    m2.mkdir()
    (m2 / "bad_abs.py").write_text(
        "from app.modules.m1_acquisition.models import RawData\n", encoding="utf-8"
    )
    (m2 / "bad_pkg.py").write_text("from app.modules import m1_acquisition\n", encoding="utf-8")
    (m2 / "bad_rel.py").write_text(
        "from ..m1_acquisition.repository import Repo\n", encoding="utf-8"
    )
    violations = find_cross_module_violations(tmp_path)
    assert len(violations) == 3


def test_forbidden_names_checker_catches_utils_and_misc(tmp_path: Path) -> None:
    """Checker catches utils.py, helpers.py, and misc/ directories."""
    (tmp_path / "utils.py").write_text("", encoding="utf-8")
    (tmp_path / "misc").mkdir()
    violations = find_forbidden_names(tmp_path)
    assert violations == ["misc", "utils.py"]
