"""Placeholder invariant tests and active M11 login-gate invariant."""

from collections.abc import Generator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated

import pytest
from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.auth import User
from app.contracts.canonical import Company, FinancialStatement
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m3_analysis.domain.engine import calculate_company_metrics
from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.profitability import calculate_net_margin
from app.modules.m4_risk.domain.engine import evaluate_all_rules
from app.modules.m11_accounts.api import require_current_user
from tests.unit.m3_analysis.example_inputs import make_inputs
from tests.unit.m4_risk.example_inputs import make_inputs as make_m4_inputs

pytestmark = pytest.mark.invariant

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_llm_number_without_evidence_is_blocked() -> None:
    """An LLM number with no Evidence record is blocked (M7, FR-11).

    A number statement whose evidence index has no record is blocked,
    recorded as unsupported, and the answer falls back to the
    deterministic template — the unverified number is never displayed.
    """
    from app.contracts.assistant import ExplanationStatement
    from app.modules.m7_explain_verify import api as m7_api

    statements = [
        ExplanationStatement(
            kind="number",
            text="Net margin is 0.12.",
            value="0.12",
            evidence_index=0,
        )
    ]
    explanation = m7_api.verify_statements(statements, [])
    assert explanation.mode == "deterministic_fallback"
    assert "0.12" not in explanation.answer_text
    assert len(explanation.claims) == 1
    assert explanation.claims[0].supported is False
    assert "no evidence at index 0" in explanation.claims[0].reason


def test_every_risk_rule_returns_its_evidence() -> None:
    """Every risk rule returns its evidence (M4)."""
    findings = evaluate_all_rules(make_m4_inputs())
    assert len(findings) == 8
    assert {finding.rule_id for finding in findings} == {f"RULE-00{index}" for index in range(1, 9)}
    for finding in findings:
        assert finding.finding_id
        assert finding.rule_id
        assert finding.reason
        assert finding.threshold_version
        assert finding.evidence.source
        assert finding.evidence.filing_or_field
        assert finding.evidence.formula
        assert finding.evidence.result
        assert finding.evidence.version
        assert finding.evidence.output_label == "rule_produced"
        assert finding.evidence.inputs is not None


def test_metric_with_missing_input_returns_not_available() -> None:
    """A metric with missing input returns 'not available', never a guess (M3)."""
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_net_margin(make_inputs("MET-005", current={}))
    assert exc_info.value.status == "insufficient_data"

    results = calculate_company_metrics(_m3_invariant_company(), _m3_invariant_statements(), [])
    net_margin = [r for r in results if r.metric_id == "MET-005"]
    assert net_margin
    assert all(r.status == "insufficient_data" for r in net_margin)
    assert all(r.value is None for r in net_margin)
    assert all(r.reason for r in net_margin)


def _m3_invariant_company() -> Company:
    """One synthetic TEST company with no revenue in any statement."""
    return Company(
        company_id="comp-test",
        name="Test Synthetic Corp",
        sector="Technology",
        market_code="US",
        fiscal_year_end_month=9,
        external_ids={"ticker": "TEST"},
    )


def _m3_invariant_statements() -> list[FinancialStatement]:
    """Two annual TEST statements that carry no revenue item at all."""
    statements = []
    for period_end in (date(2023, 9, 30), date(2024, 9, 30)):
        statements.append(
            FinancialStatement(
                statement_id=f"stmt-{period_end.year}",
                company_id="comp-test",
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=f"accn-{period_end.year}",
                filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
                items={"net_income": Decimal("120"), "total_assets": Decimal("1500")},
            )
        )
    return statements


def test_saved_analysis_without_login_is_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A saved analysis or assistant history request without login is rejected (M11, FR-19.9)."""
    db_file = tmp_path / "m11_invariant.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    app = create_app()

    @app.get("/api/v1/analyses/saved")
    def saved_analysis_gate(
        user: Annotated[User, Depends(require_current_user)],
    ) -> dict[str, str]:
        return {"owner": user.id}

    def _override_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db

    with TestClient(app) as client:
        unauth = client.get("/api/v1/analyses/saved")
        assert unauth.status_code == 401
        assert unauth.json()["error"] == "unauthorized"
        assert unauth.json()["message_ur"]

        # Register + login passes the login gate, then logout rejects again.
        assert (
            client.post(
                "/api/v1/auth/register",
                json={"name": "Sohail", "email": "sohail@example.com", "password": "Password123"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "sohail@example.com", "password": "Password123"},
            ).status_code
            == 200
        )
        assert client.get("/api/v1/analyses/saved").status_code == 200
        assert client.post("/api/v1/auth/logout").status_code == 200
        assert client.get("/api/v1/analyses/saved").status_code == 401

    engine.dispose()


def test_assistant_answer_never_shows_a_number_without_its_citation() -> None:
    """An assistant answer never shows a number without metric, period, formula, source (M8).

    Every decimal number in the answer text must be backed by a cited
    Evidence record: its result (at stored precision), its formula, or
    one of its input values (where peer min/max live). Every cited
    record carries a formula, source and filing reference, and the text
    names the metric, period, formula and source.
    """

    from app.modules.m7_explain_verify import api as m7_api
    from app.modules.m7_explain_verify.domain.number_match import (
        displayed_form_traces,
        values_match_at_stored_precision,
    )
    from app.modules.m7_explain_verify.domain.text_guard import displayed_number_spans
    from app.modules.m8_assistant.domain import draft_builder
    from tests.unit.m6_evidence.example_inputs import (
        make_evidence,
        make_finding,
        make_metric,
        make_peer_metric,
    )

    metric = make_metric("MET-005", Decimal("0.120000"))
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    # Real M5 evidence carries the peer values in its inputs (see
    # m5_peers/domain/outcome.py); the fixture default has empty inputs.
    comparison = make_peer_metric("MET-005").model_copy(
        update={
            "evidence": make_evidence(
                result="0.100000",
                formula="median and range of peer values (FR-8)",
                inputs={
                    "target_value": "0.120000",
                    "peer.comp-peer-1.value": "0.060000",
                    "peer.comp-peer-2.value": "0.100000",
                    "peer.comp-peer-3.value": "0.200000",
                },
            )
        }
    )
    draft = draft_builder.merge_drafts(
        draft_builder.draft_for_metrics("en", [metric]),
        draft_builder.draft_for_findings("en", [finding]),
        draft_builder.draft_for_comparison("en", [comparison], {"MET-005": metric}),
    )
    explanation = m7_api.verify_statements(
        draft.statements, draft.evidence, draft.findings, list(draft.contexts)
    )
    assert explanation.mode == "llm_verified"
    text = explanation.answer_text
    for span in displayed_number_spans(text):
        token = span.rstrip("%×").split(" ")[0].lstrip("$€£+-")
        # A figure is backed when it traces to a cited record in that
        # record's own unit/metric context (the draft's contexts), or
        # its bare token is quoted from the record's formula/inputs.
        backed = any(
            (
                record in explanation.cited_evidence
                and displayed_form_traces(span, record.result, context)
            )
            or token in record.formula
            or any(
                values_match_at_stored_precision(token, value) for value in record.inputs.values()
            )
            for record, context in zip(draft.evidence, draft.contexts, strict=True)
            if record in explanation.cited_evidence
        )
        assert backed, f"Figure {span} has no cited evidence: {text}"
    for record in explanation.cited_evidence:
        assert record.formula.strip()
        assert record.source.strip()
        assert record.filing_or_field.strip()
    assert "Net margin" in text
    assert "MET-005" not in text
    assert "30 September 2024" in text
    assert "test formula" in text
    assert "SEC EDGAR" in text


def test_peer_comparison_never_returns_a_ranking() -> None:
    """A peer comparison never returns a ranking or a 'best company' (M5)."""
    from app.contracts.peers import PeerComparison
    from app.modules.m5_peers.domain.comparison import compare_all_metrics
    from tests.unit.m5_peers.example_inputs import make_inputs

    # Peers deliberately out of value order: the result must keep input
    # order, never sort companies by value.
    inputs = make_inputs(
        Decimal("0.15"),
        [Decimal("0.20"), Decimal("0.10"), Decimal("0.12")],
    )
    comparisons = compare_all_metrics((inputs,))
    assert len(comparisons) == 1
    comparison = comparisons[0]
    assert comparison.peer_median == Decimal("0.12")
    assert comparison.target_position == "above_median"
    assert [value.company_id for value in comparison.peer_values] == [
        "comp-peer-1",
        "comp-peer-2",
        "comp-peer-3",
    ]

    full = PeerComparison(
        comparison_id="comp-test-comparison",
        target_company_id="comp-target",
        peer_company_ids=["comp-peer-1", "comp-peer-2", "comp-peer-3"],
        comparisons=comparisons,
        created_at=datetime.now(UTC),
    )
    dumped = full.model_dump_json().lower()
    assert "rank" not in dumped
    assert "best" not in dumped
    for metric in comparisons:
        assert set(type(metric).model_fields) == {
            "metric_id",
            "name",
            "target_company_id",
            "target_position",
            "peer_median",
            "peer_min",
            "peer_max",
            "status",
            "reason",
            "fiscal_year_mismatch_flagged",
            "peer_values",
            "eligible_peer_count",
            "excluded_peer_count",
            "min_peers",
            "target_value",
            "difference_from_median",
            "normalization",
            "driver_note",
            "evidence",
            "contract_version",
        }
        assert metric.target_position in {
            "above_median",
            "below_median",
            "at_median",
            "not_comparable",
        }


def test_report_never_shows_a_figure_without_its_evidence() -> None:
    """A report never shows a figure without its Evidence record (M6)."""
    from app.modules.m6_evidence.domain.evidence_view import find_figure_evidence
    from app.modules.m6_evidence.domain.figure_ids import (
        finding_figure_id,
        metric_figure_id,
        peer_figure_id,
    )
    from app.modules.m6_evidence.domain.provenance import collect_provenance_gaps
    from app.modules.m6_evidence.domain.report_builder import build_report
    from tests.unit.m6_evidence.example_inputs import (
        COMPANY_ID,
        CREATED_AT,
        REPORT_ID,
        make_comparison,
        make_data_quality_report,
        make_finding,
        make_metric,
    )

    metrics = [
        make_metric("MET-005", Decimal("0.120000")),
        make_metric("MET-013", None, status="insufficient_data", reason="no interest expense"),
    ]
    findings = [make_finding(), make_finding("RULE-002", triggered=True)]
    comparison = make_comparison()
    report = build_report(
        report_id=REPORT_ID,
        company_id=COMPANY_ID,
        created_at=CREATED_AT,
        metrics=metrics,
        findings=findings,
        comparison=comparison,
        data_quality=make_data_quality_report(),
    )
    assert collect_provenance_gaps(metrics, findings, comparison) == []
    assert report.data_quality.provenance_complete is True

    figure_ids = [
        metric_figure_id(result.metric_id, result.period_end) for result in report.metrics.results
    ]
    figure_ids += [finding_figure_id(finding.rule_id) for finding in report.findings.findings]
    assert report.peers.comparison is not None
    figure_ids += [
        peer_figure_id(metric.metric_id) for metric in report.peers.comparison.comparisons
    ]
    assert figure_ids, "Expected at least one figure in the report"
    for figure_id in figure_ids:
        evidence = find_figure_evidence(report, figure_id)
        assert evidence is not None, f"Figure without evidence: {figure_id}"
        assert evidence.source
        assert evidence.filing_or_field
        assert evidence.formula
        assert evidence.result
        assert evidence.version
        assert evidence.output_label in {
            "provider_retrieved",
            "system_calculated",
            "rule_produced",
            "llm_generated",
        }
        assert evidence.timestamp.tzinfo is not None

    # A report built from no runs has no figures — and still no figure
    # without evidence, because no section is silently invented.
    empty = build_report(
        report_id="report-empty",
        company_id=COMPANY_ID,
        created_at=CREATED_AT,
        metrics=None,
        findings=None,
        comparison=None,
        data_quality=None,
    )
    assert empty.metrics.results == []
    assert empty.findings.findings == []
    assert empty.peers.comparison is None
    assert collect_provenance_gaps([], [], None) == []
