#!/usr/bin/env python3
"""Negative tests for validate_inventory on temp copies."""
import copy, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from validate_inventory import validate
HERE=Path(__file__).resolve().parent
inv=json.loads((HERE/"inventory.json").read_text())
sys.path.insert(0,str(HERE)); from build_coverage import build
base=build(inv,None)
assert validate(base,inv)==[], "valid input must pass"
def mutated(fn):
    c=copy.deepcopy(base); fn(c); return validate(c,inv)
assert mutated(lambda c: c["items"].pop()), "removed ID must fail"
assert mutated(lambda c: c["items"].append(dict(c["items"][0]))), "duplicate must fail"
assert mutated(lambda c: c["items"][0].update(frontend_status="COMPLETE")), "forged COMPLETE must fail"
assert mutated(lambda c: c.update(baseline_sha="0"*40)), "stale SHA must fail"
assert mutated(lambda c: c["items"][0].update(test_cases=[{"case_id":"fe04.01.primary","outcome":"skipped"},{"case_id":"fe04.01.primary","outcome":"passed"}])), "contradictory/skipped must fail"
assert mutated(lambda c: c["counts"].update(total=1)), "inconsistent counts must fail"
print("validator negative tests: 7/7 passed")
