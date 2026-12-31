#!/usr/bin/env python3
"""Phase 11 QA inventory: reconcile routes/endpoints/i18n/docs from source.

Read-only over the repo (writes only the JSON named by --out). No network,
no production calculation imports: counts come from committed artifacts
(backend/openapi.json, packages/i18n, source tree, docs tree) so the
inventory can be regenerated and diffed in review (P11-023, P13-012).
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
METHODS = ("get", "post", "put", "patch", "delete")


def flat_keys(data: dict, prefix: str = "") -> dict[str, object]:
    out: dict[str, object] = {}
    for key, value in data.items():
        name = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            out.update(flat_keys(value, name))
        else:
            out[name] = value
    return out


def endpoints() -> list[dict[str, str]]:
    spec = json.loads((ROOT / "backend/openapi.json").read_text(encoding="utf-8"))
    rows = []
    for path, operations in sorted(spec["paths"].items()):
        for method in METHODS:
            if method in operations:
                rows.append(
                    {
                        "method": method.upper(),
                        "path": path,
                        "operation_id": operations[method].get("operationId", ""),
                        "module": path.split("/")[3] if path.startswith("/api/v1/") else "health",
                    }
                )
    return rows


def screen_dirs(base: str) -> list[str]:
    root = ROOT / base / "src/features"
    return sorted(p.name for p in root.iterdir() if p.is_dir()) if root.exists() else []


def test_files(base: str) -> list[str]:
    root = ROOT / base
    return sorted(
        str(p.relative_to(ROOT))
        for p in root.rglob("*")
        if p.is_file()
        and "node_modules" not in p.parts
        and "__pycache__" not in p.parts
        and (p.name.startswith("test_") and p.suffix == ".py" or ".test." in p.name)
    )


def tables() -> list[str]:
    names = set()
    for path in (ROOT / "backend/app").rglob("*.py"):
        names.update(re.findall(r'__tablename__\s*=\s*"([^"]+)"', path.read_text(encoding="utf-8")))
    return sorted(names)


def migrations() -> list[str]:
    root = ROOT / "backend/alembic/versions"
    return sorted(p.name for p in root.glob("*.py"))


def build() -> dict:
    en = flat_keys(json.loads((ROOT / "packages/i18n/src/en.json").read_text(encoding="utf-8")))
    ur = flat_keys(json.loads((ROOT / "packages/i18n/src/ur.json").read_text(encoding="utf-8")))
    eps = endpoints()
    web, mobile = screen_dirs("frontend"), screen_dirs("mobile")
    docs = sorted(
        str(p.relative_to(ROOT)) for p in (ROOT / "docs").rglob("*.md") if p.is_file()
    )
    return {
        "schema": "phase11-interface-inventory/v1",
        "endpoints": eps,
        "endpoint_counts": {
            "paths": len({e["path"] for e in eps}),
            "operations": len(eps),
            "by_method": dict(sorted(collections.Counter(e["method"] for e in eps).items())),
            "by_module": dict(sorted(collections.Counter(e["module"] for e in eps).items())),
        },
        "roles": ["anonymous (public cover/docs/health)", "User", "Admin"],
        "web_feature_dirs": web,
        "mobile_feature_dirs": mobile,
        "feature_dirs_web_only": sorted(set(web) - set(mobile)),
        "feature_dirs_mobile_only": sorted(set(mobile) - set(web)),
        "i18n": {
            "en_keys": len(en),
            "ur_keys": len(ur),
            "missing_in_ur": sorted(set(en) - set(ur)),
            "extra_in_ur": sorted(set(ur) - set(en)),
            "empty_en": sum(1 for v in en.values() if not str(v).strip()),
            "empty_ur": sum(1 for v in ur.values() if not str(v).strip()),
            "identical_values": sum(1 for k in en if en.get(k) == ur.get(k)),
        },
        "database_tables": tables(),
        "migrations": migrations(),
        "test_files": {
            "backend": test_files("backend/tests"),
            "frontend": test_files("frontend/src"),
            "mobile": test_files("mobile/src"),
        },
        "docs_markdown_files": docs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", help="write JSON here instead of stdout")
    args = parser.parse_args()
    text = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    if args.out:
        pathlib.Path(args.out).write_text(text, encoding="utf-8")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
