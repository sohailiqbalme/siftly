# m10_evaluation — NFR-6 user-study protocol check (R-06).
#
# The study itself is BLOCKED (it needs 10–15 real target users), so
# this test checks the protocol, not a result: the protocol document
# exists, it contains the set tasks, the questionnaire, the timing
# sheet and the participant bar, and it states plainly that no study
# has run yet. A protocol that cannot be run from is not a protocol.

from pathlib import Path

import pytest

pytestmark = [pytest.mark.evaluation, pytest.mark.unit]

PROTOCOL = Path(__file__).resolve().parents[3] / "docs/05-quality/user-study-protocol.md"


def test_nfr6_protocol_is_complete_and_states_no_study_has_run() -> None:
    """NFR-6: a stranger could run the study from the protocol — and no study has run."""
    assert PROTOCOL.exists(), "user-study-protocol.md is missing"
    text = PROTOCOL.read_text(encoding="utf-8")
    for section in (
        "## Participant bar",
        "## Task script",
        "## Questionnaire",
        "## Timing sheet",
        "## Success bar",
    ):
        assert section in text, f"protocol is missing {section}"
    assert "10 to 15 target users" in text
    assert "No study has\nrun yet" in text or "No study has run yet" in text
    assert "no participants have been recruited" in text
    assert "no pass rate exists" in text
    assert "80%" in text
    print(
        "\nEVAL-RESULT nfr6 protocol: complete (tasks + questionnaire + "
        "timing sheet + participant bar); study BLOCKED — no participants yet"
    )
