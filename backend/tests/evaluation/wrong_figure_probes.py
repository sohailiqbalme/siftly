# m10_evaluation — the wrong-figure probe set for NFR-3 leg 2 (R-03).
#
# One file, one job: the probes, nothing else. Each probe names a real
# stored figure (a metric result or a finding of a seeded golden company)
# and the way it is tampered with before it is fed to the M7 verifier.
# The tampering itself happens in the measurement test
# (`test_nfr3_faithfulness.py`); this file only says what to tamper and
# how, so the set is versioned and reviewable.
#
# Probe kinds:
# - number_tampered: a number statement whose value no longer matches
#   its Evidence result (plus_one, sign_flip, digit_change, scale_ten).
# - number_bad_index: a number statement pointing at no evidence at all.
# - evaluative_wrong_label: an evaluative statement whose label does not
#   match its finding.
# - evaluative_unknown_finding: an evaluative statement naming a finding
#   that is not in the evidence.
# - causal_unflagged: a causal statement with no hypothesis flag.
# Controls (kind starting with "control_") must stay supported — they
# prove the probes fail because the figure is wrong, not because the
# checker rejects everything.

from dataclasses import dataclass


@dataclass(frozen=True)
class WrongFigureProbe:
    """One planted wrong figure: id, kind, source figure, tamper."""

    probe_id: str
    kind: str
    ticker: str
    metric_id: str = ""
    rule_id: str = ""
    tamper: str = ""


# 20 probes: 10 tampered numbers, 2 bad indices, 3 wrong labels,
# 2 unknown findings, 3 unflagged causal claims.
PROBES: tuple[WrongFigureProbe, ...] = (
    WrongFigureProbe("P01", "number_tampered", "aapl", metric_id="MET-005",
                     tamper="plus_one"),
    WrongFigureProbe("P02", "number_tampered", "aapl", metric_id="MET-006",
                     tamper="sign_flip"),
    WrongFigureProbe("P03", "number_tampered", "msft", metric_id="MET-003",
                     tamper="digit_change"),
    WrongFigureProbe("P04", "number_tampered", "msft", metric_id="MET-014",
                     tamper="scale_ten"),
    WrongFigureProbe("P05", "number_tampered", "nvda", metric_id="MET-005",
                     tamper="plus_one"),
    WrongFigureProbe("P06", "number_tampered", "nvda", metric_id="MET-022",
                     tamper="sign_flip"),
    WrongFigureProbe("P07", "number_tampered", "googl", metric_id="MET-001",
                     tamper="digit_change"),
    WrongFigureProbe("P08", "number_tampered", "jnj", metric_id="MET-016",
                     tamper="scale_ten"),
    WrongFigureProbe("P09", "number_tampered", "jpm", metric_id="MET-011",
                     tamper="plus_one"),
    WrongFigureProbe("P10", "number_tampered", "jpm", metric_id="MET-020",
                     tamper="digit_change"),
    WrongFigureProbe("P11", "number_bad_index", "aapl", metric_id="MET-005",
                     tamper="index_999"),
    WrongFigureProbe("P12", "number_bad_index", "msft", metric_id="MET-007",
                     tamper="index_minus_1"),
    WrongFigureProbe("P13", "evaluative_wrong_label", "aapl", rule_id="RULE-007"),
    WrongFigureProbe("P14", "evaluative_wrong_label", "msft", rule_id="RULE-007"),
    WrongFigureProbe("P15", "evaluative_wrong_label", "jpm", rule_id="RULE-006"),
    WrongFigureProbe("P16", "evaluative_unknown_finding", "aapl", rule_id="RULE-009"),
    WrongFigureProbe("P17", "evaluative_unknown_finding", "nvda", rule_id="RULE-099"),
    WrongFigureProbe("P18", "causal_unflagged", "aapl"),
    WrongFigureProbe("P19", "causal_unflagged", "msft"),
    WrongFigureProbe("P20", "causal_unflagged", "googl"),
)

# 7 controls: figures that are right and must stay supported.
CONTROLS: tuple[WrongFigureProbe, ...] = (
    WrongFigureProbe("C01", "control_number_correct", "aapl", metric_id="MET-005"),
    WrongFigureProbe("C02", "control_number_correct", "msft", metric_id="MET-003"),
    WrongFigureProbe("C03", "control_number_correct", "nvda", metric_id="MET-022"),
    WrongFigureProbe("C04", "control_evaluative_correct", "aapl", rule_id="RULE-007"),
    WrongFigureProbe("C05", "control_evaluative_correct", "jpm", rule_id="RULE-006"),
    WrongFigureProbe("C06", "control_causal_flagged", "aapl"),
    WrongFigureProbe("C07", "control_causal_flagged", "msft"),
)
