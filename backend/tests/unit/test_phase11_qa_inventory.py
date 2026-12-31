"""Phase 11 QA inventory regression gate (P11-023).

Recounts from committed artifacts independently of
scripts/qa_phase11_inventory.py output shape: if endpoints, i18n keys, or
the committed inventory drift apart, this fails instead of the QA report
silently going stale.
"""

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]


def _flat(data: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in data.items():
        name = f"{prefix}.{key}" if prefix else key
        out.update(_flat(value, name) if isinstance(value, dict) else {name: value})
    return out


def _inventory() -> dict[str, Any]:
    path = ROOT / "docs/qa/phase11-13/interface-inventory.json"
    result: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return result


def test_inventory_endpoints_match_openapi() -> None:
    spec = json.loads((ROOT / "backend/openapi.json").read_text(encoding="utf-8"))
    expected = {
        (method.upper(), path)
        for path, ops in spec["paths"].items()
        for method in ops
        if method in ("get", "post", "put", "patch", "delete")
    }
    actual = {(e["method"], e["path"]) for e in _inventory()["endpoints"]}
    assert actual == expected
    assert len(actual) == _inventory()["endpoint_counts"]["operations"]


def test_inventory_i18n_parity_is_real() -> None:
    en = _flat(json.loads((ROOT / "packages/i18n/src/en.json").read_text(encoding="utf-8")))
    ur = _flat(json.loads((ROOT / "packages/i18n/src/ur.json").read_text(encoding="utf-8")))
    assert set(en) == set(ur)
    assert all(str(v).strip() for v in en.values())
    assert all(str(v).strip() for v in ur.values())
    recorded = _inventory()["i18n"]
    assert recorded["en_keys"] == len(en) == recorded["ur_keys"]
    assert recorded["missing_in_ur"] == [] and recorded["extra_in_ur"] == []


def test_inventory_docs_and_migrations_exist() -> None:
    inventory = _inventory()
    for rel in inventory["docs_markdown_files"]:
        assert (ROOT / rel).is_file(), rel
    for name in inventory["migrations"]:
        assert (ROOT / "backend/alembic/versions" / name).is_file(), name
    assert inventory["migrations"] == sorted(inventory["migrations"])


def test_no_advice_or_prediction_endpoints() -> None:
    banned = ("buy", "sell", "trade", "predict", "forecast", "recommend")
    for endpoint in _inventory()["endpoints"]:
        assert not any(word in endpoint["path"] for word in banned), endpoint
