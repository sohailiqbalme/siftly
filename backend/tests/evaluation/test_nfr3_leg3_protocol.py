# m10_evaluation — NFR-3 leg 3 comparison protocol check (R-03).
#
# Leg 3 is BLOCKED (no real LLM, no baseline model), so this test
# checks the protocol, not a result: the protocol document exists, it
# fixes the same questions and the same scoring as legs 1–2, it names
# the decisions that must be made (provider, model, budget), and it
# states plainly that no baseline has run. A fake baseline is never
# run and never called an open LLM.

from pathlib import Path

import pytest

pytestmark = [pytest.mark.evaluation, pytest.mark.unit]

PROTOCOL = Path(__file__).resolve().parents[3] / "docs/05-quality/open-llm-comparison-protocol.md"


def test_nfr3_leg3_protocol_is_complete_and_blocked() -> None:
    """NFR-3 leg 3: the comparison protocol is written; the run is BLOCKED."""
    assert PROTOCOL.exists(), "open-llm-comparison-protocol.md is missing"
    text = PROTOCOL.read_text(encoding="utf-8")
    for section in (
        "## What is compared",
        "## The baseline model",
        "## How the baseline is asked",
        "## How it is scored",
    ):
        assert section in text, f"protocol is missing {section}"
    assert "No baseline has run" in text
    assert "TODO(supervisor)" in text
    assert "Never run a fake baseline and call it an open" in text
    assert "50-question set" in text
    print(
        "\nEVAL-RESULT nfr3_leg3 protocol: complete (same questions, same "
        "scoring); comparison BLOCKED — no baseline model chosen"
    )
