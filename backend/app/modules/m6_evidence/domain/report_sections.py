# m6_evidence — the 23 report sections (Phase 06, FR-9/FR-10).
"""Pure section assembly: persisted outputs in, sections out, no I/O.

Every section is always present in fixed order. A section backed by
stored data lists its figure ids and evidence references; a section
whose source does not exist in this system (segment mix, ownership,
management, company-level economic exposure, recent developments,
scenarios) is `not_available` with the missing source named — never
filled with an estimate, a forecast, or sample data. Observed facts,
scenarios, explanations, limitations, methodology and references are
separate `kind`s so they can never be read as one another.
"""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from app.contracts.canonical import Company, DataQualityReport, FinancialStatement
from app.contracts.filing_events import FilingEventCheck
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison
from app.contracts.report import ReportSection
from app.contracts.risk import RiskFinding
from app.core.evidence_links import resolve_source_link
from app.modules.m6_evidence.domain.figure_ids import (
    finding_figure_id,
    metric_figure_id,
    peer_figure_id,
)

# (section_id, title_en, title_ur, kind) in fixed report order.
SECTION_CATALOGUE: tuple[tuple[str, str, str, str], ...] = (
    ("company_overview", "Company overview", "کمپنی کا جائزہ", "fact"),
    ("executive_summary", "Executive summary", "خلاصہ", "explanation"),
    ("business_segments", "Business and revenue segments", "کاروبار اور آمدنی کے حصے", "fact"),
    ("financial_statements", "Financial statements", "مالی بیانات", "fact"),
    ("performance", "Performance", "کارکردگی", "fact"),
    ("profitability", "Profitability", "منافع بخشی", "fact"),
    ("liquidity", "Liquidity", "روانی", "fact"),
    ("solvency", "Solvency", "ادائیگی کی صلاحیت", "fact"),
    ("cash_flow", "Cash flow", "نقد بہاؤ", "fact"),
    ("earnings_quality", "Earnings quality", "آمدنی کا معیار", "fact"),
    ("valuation", "Valuation", "قدر کا اندازہ", "fact"),
    ("growth", "Growth", "ترقی", "fact"),
    ("dividends", "Dividends", "منافع حصص", "fact"),
    ("peers", "Peer comparison", "ہم مرتبہ کمپنیوں سے موازنہ", "fact"),
    ("ownership", "Ownership", "ملکیت", "fact"),
    ("management", "Management", "انتظامیہ", "fact"),
    ("economic_exposure", "Economic exposure", "معاشی اثرات", "fact"),
    ("recent_developments", "Recent developments", "حالیہ پیش رفت", "fact"),
    ("risks", "Risks", "خطرات", "fact"),
    ("scenarios", "Scenarios", "ممکنہ صورتیں", "scenario"),
    ("limitations", "Limitations", "حدود", "limitation"),
    ("methodology", "Methodology", "طریقہ کار", "methodology"),
    ("references", "References", "حوالہ جات", "reference"),
)

# Same versioned methodology record as config/methodology_catalogue.yaml
# (P04-046): product, exports and docs cite these exact references with
# their verification status. The catalogue gate
# (scripts/check_methodology_catalogue.py) fails if these drift from the
# YAML. Book edition/pages stay blocked — never invented; thesis sync
# remains a Phase 12 item.
METHODOLOGY_CATALOGUE_VERSION = "1.1.0"
METHODOLOGY_REFERENCES: tuple[str, ...] = (
    "REF-SEC [3] SEC Beginners' Guide to Financial Statements "
    "(verified_unpaginated, sec.gov sections, checked 2026-12-31)",
    "REF-FASB-CON8 FASB Concepts Statement No. 8 Ch. 4 element "
    "definitions E16/E37/E61/E80/E81 (verified_unpaginated, checked "
    "2026-12-31; not an authoritative ASC/IFRS paragraph)",
    "REF-SLOAN [4] Sloan (1996) The Accounting Review 71(3) 289-315 "
    "doi:10.2308/tar-9608042309 (verified)",
    "REF-PIOTROSKI [5] Piotroski (2000) Journal of Accounting Research "
    "38 (Supplement) 1-41 doi:10.2307/2672906 (verified)",
    "REF-ALTMAN [24] Altman (1968) The Journal of Finance 23(4) 589-609 "
    "doi:10.1111/j.1540-6261.1968.tb00843.x (verified)",
    "REF-GRAHAM-DODD [25] Graham and Dodd, Security Analysis "
    "(blocked_inaccessible_edition: edition/chapter/page/ISBN not "
    "verified from a lawfully accessible copy; none invented)",
)

# Metric ids per data-backed section (config/metrics.yaml groups).
_SECTION_METRICS: dict[str, tuple[str, ...]] = {
    "performance": ("MET-017", "MET-018", "MET-019", "MET-024", "MET-025"),
    "profitability": ("MET-003", "MET-004", "MET-005", "MET-006", "MET-007", "MET-008"),
    "liquidity": ("MET-009", "MET-010"),
    "solvency": ("MET-011", "MET-012", "MET-013"),
    "cash_flow": ("MET-014", "MET-015", "MET-016"),
    "earnings_quality": ("MET-024", "MET-026"),
    "valuation": ("MET-020", "MET-021", "MET-022", "MET-023"),
    "growth": ("MET-001", "MET-002"),
    "dividends": ("MET-023",),
}

_UNAVAILABLE_REASONS: dict[str, str] = {
    "business_segments": (
        "segment revenue mix is not stored from any authorised source; "
        "it is not estimated from total revenue"
    ),
    "ownership": (
        "no authorised ownership/holder data source is connected; holder figures are not invented"
    ),
    "management": ("no authorised management/officer data source is connected"),
    "economic_exposure": (
        "no stored company-level economic exposure data (geography, "
        "currency, commodity or rate sensitivity) is available; macro "
        "indicators are not presented as company exposure"
    ),
    "recent_developments": (
        "no filing-event check is stored for this company and no "
        "authorised news source is connected; filing dates in the "
        "statements section are the only dated developments shown"
    ),
    "scenarios": (
        "no scenario or forecast model is approved in this system; "
        "observed facts are reported without projected outcomes, and "
        "no price prediction or advice is given"
    ),
}


def _evidence_refs(rows: Sequence[MetricResult]) -> list[str]:
    refs = {
        f"{row.evidence.source} {row.evidence.filing_or_field} "
        f"formula {row.evidence.formula} v{row.evidence.version}"
        for row in rows
    }
    return sorted(refs)


def build_sections(
    *,
    company: Company | None,
    metrics: Sequence[MetricResult],
    findings: Sequence[RiskFinding],
    comparison: PeerComparison | None,
    data_quality: DataQualityReport | None,
    statements: Sequence[FinancialStatement],
    filing_event_check: FilingEventCheck | None = None,
) -> list[ReportSection]:
    """Assemble all 23 sections from persisted outputs only."""
    latest_period: date | None = max((row.period_end for row in metrics), default=None)
    sections: list[ReportSection] = []

    def add(
        section_id: str,
        *,
        status: str,
        reason: str = "",
        summary: str = "",
        figure_ids: list[str] | None = None,
        evidence_refs: list[str] | None = None,
        freshness: date | None = None,
    ) -> None:
        title_en, title_ur, kind = next(
            (en, ur, k) for sid, en, ur, k in SECTION_CATALOGUE if sid == section_id
        )
        sections.append(
            ReportSection(
                section_id=section_id,
                title_en=title_en,
                title_ur=title_ur,
                kind=kind,  # type: ignore[arg-type]
                status=status,  # type: ignore[arg-type]
                reason=reason,
                summary=summary,
                figure_ids=figure_ids or [],
                evidence_refs=evidence_refs or [],
                freshness_as_of=freshness,
            )
        )

    # 1 overview
    if company is not None:
        add(
            "company_overview",
            status="available",
            summary=(
                f"{company.name}; sector {company.sector}; market "
                f"{company.market_code}; fiscal year-end month "
                f"{company.fiscal_year_end_month}"
            ),
            freshness=latest_period,
        )
    else:
        add(
            "company_overview",
            status="not_available",
            reason="company identity was not supplied to the report builder",
        )

    # 2 executive summary: deterministic counts only, no advice.
    computed = [row for row in metrics if row.status == "computed"]
    if metrics:
        triggered = [f for f in findings if f.triggered]
        add(
            "executive_summary",
            status="available",
            summary=(
                f"{len(computed)} of {len(metrics)} metric figures computed; "
                f"{len(metrics) - len(computed)} not available with reasons; "
                f"{len(triggered)} risk finding(s) triggered of "
                f"{len(findings)} checked; educational only, no advice"
            ),
            figure_ids=[metric_figure_id(r.metric_id, r.period_end) for r in computed[:5]],
            freshness=latest_period,
        )
    else:
        add(
            "executive_summary",
            status="not_available",
            reason="no persisted metric run for this company yet",
        )

    # 3 segments: stored segment revenue only, never estimated.
    annual = [s for s in statements if s.period_type == "annual"]
    segment_statement = max(annual, key=lambda s: (s.period_end, s.filed_at)) if annual else None
    segment_items = (
        {
            key.removeprefix("segment:"): value
            for key, value in segment_statement.items.items()
            if key.startswith("segment:") and value > 0
        }
        if segment_statement is not None
        else {}
    )
    segment_total = sum(segment_items.values(), Decimal(0))
    if segment_statement is not None and segment_items and segment_total > 0:
        shares = sorted(
            ((name, value / segment_total) for name, value in segment_items.items()),
            key=lambda item: (-item[1], item[0]),
        )
        add(
            "business_segments",
            status="available",
            summary=(
                f"segment revenue mix for period ending "
                f"{segment_statement.period_end.isoformat()} "
                f"({segment_statement.currency}): "
                + ", ".join(f"{name} {share:.1%}" for name, share in shares)
                + "; shares of stored segment revenue only"
            ),
            evidence_refs=[
                f"{segment_statement.provider} {segment_statement.filing_type} "
                f"{segment_statement.filing_reference} segment revenue items"
            ],
            freshness=segment_statement.period_end,
        )
    else:
        add(
            "business_segments",
            status="not_available",
            reason=_UNAVAILABLE_REASONS["business_segments"],
        )

    # 4 statements
    if statements:
        add(
            "financial_statements",
            status="available",
            summary=(
                f"{len(statements)} validated statement(s), latest period "
                f"{max(s.period_end for s in statements).isoformat()}"
            ),
            evidence_refs=sorted(
                {
                    f"{s.provider} {s.filing_type} {s.filing_reference} "
                    f"period {s.period_end.isoformat()} filed "
                    f"{s.filed_at.date().isoformat()} {s.currency} v{s.version}"
                    for s in statements
                }
            ),
            freshness=max(s.period_end for s in statements),
        )
    else:
        add(
            "financial_statements",
            status="not_available",
            reason="no validated statements are stored for this company",
        )

    # 5-13 metric-group sections
    for section_id, metric_ids in _SECTION_METRICS.items():
        rows = [row for row in metrics if row.metric_id in metric_ids]
        computed_rows = [row for row in rows if row.status == "computed"]
        if computed_rows:
            unavailable = [row for row in rows if row.status != "computed"]
            note = (
                f"; {len(unavailable)} figure(s) not available with reasons in the table"
                if unavailable
                else ""
            )
            if section_id == "valuation":
                note += (
                    "; price-based figures use stored quote labelling only, "
                    "the raw close is withheld, and no licensed primary "
                    "price provider is connected"
                )
            add(
                section_id,
                status="available",
                summary=f"{len(computed_rows)} computed figure(s){note}",
                figure_ids=[metric_figure_id(r.metric_id, r.period_end) for r in computed_rows],
                evidence_refs=_evidence_refs(computed_rows),
                freshness=max(r.period_end for r in computed_rows),
            )
        elif rows:
            reasons = sorted({f"{r.metric_id}: {r.reason}" for r in rows if r.reason})
            add(
                section_id,
                status="not_available",
                reason="; ".join(reasons) or "no computed figure in this section",
            )
        else:
            add(
                section_id,
                status="not_available",
                reason="no persisted metric run covers this section yet",
            )

    # 14 peers
    if comparison is not None and comparison.comparisons:
        add(
            "peers",
            status="available",
            summary=(
                f"median and range only over {len(comparison.peer_company_ids)} "
                f"selected peer(s), selection {comparison.selection_mode}; "
                "no ranking or best company"
            ),
            figure_ids=[peer_figure_id(c.metric_id) for c in comparison.comparisons],
            evidence_refs=sorted(
                {
                    f"{c.evidence.source} {c.evidence.formula} v{c.evidence.version}"
                    for c in comparison.comparisons
                }
            ),
            freshness=latest_period,
        )
    else:
        add(
            "peers",
            status="not_available",
            reason="no persisted peer comparison for this company yet",
        )

    # 15-17 no-source sections: honest unavailable, never invented.
    for section_id in ("ownership", "management", "economic_exposure"):
        add(section_id, status="not_available", reason=_UNAVAILABLE_REASONS[section_id])

    # 18 recent developments: stored filing-event check evidence only
    # (late-filing notices, auditor changes, non-reliance restatements).
    # This is not a news feed and is never labelled as one.
    check = filing_event_check
    if check is not None and check.status == "events_found" and check.events:
        add(
            "recent_developments",
            status="available",
            summary=(
                f"{len(check.events)} filing event(s) in the checked feed "
                f"({check.checked_from} to {check.checked_to}): "
                + "; ".join(
                    f"{event.filing_date.isoformat()} {event.form} {event.kind}"
                    for event in check.events[:5]
                )
                + "; filing events only, not a news feed"
            ),
            evidence_refs=sorted(
                {
                    f"{event.source} {event.form} {event.accession_number} {event.filing_url}"
                    for event in check.events
                }
            ),
            freshness=max(event.filing_date for event in check.events),
        )
    elif check is not None and check.status == "none_found":
        add(
            "recent_developments",
            status="available",
            summary=(
                f"filing-event feed checked {check.checked_from} to "
                f"{check.checked_to}: none of the checked event kinds found "
                "in the data checked (not a claim that nothing happened); "
                "no authorised news source is connected"
            ),
            freshness=check.checked_to,
        )
    else:
        add(
            "recent_developments",
            status="not_available",
            reason=_UNAVAILABLE_REASONS["recent_developments"],
        )

    # 19 risks
    if findings:
        add(
            "risks",
            status="available",
            summary=(
                f"{sum(1 for f in findings if f.triggered)} triggered of "
                f"{len(findings)} rule finding(s); findings are observations "
                "against configured thresholds, not advice"
            ),
            figure_ids=[finding_figure_id(f.rule_id) for f in findings],
            evidence_refs=sorted(
                {
                    f"{f.evidence.source} {f.evidence.formula} threshold v{f.threshold_version}"
                    for f in findings
                }
            ),
            freshness=max(f.period_end for f in findings),
        )
    else:
        add(
            "risks",
            status="not_available",
            reason="no persisted risk run for this company yet",
        )

    # 20 scenarios: separated kind, honestly unavailable.
    add("scenarios", status="not_available", reason=_UNAVAILABLE_REASONS["scenarios"])

    # 21 limitations: always available, names the standing limits.
    quality = ""
    if data_quality is not None:
        quality = (
            f" Data quality {'passed' if data_quality.passed else 'did not pass'}, "
            f"{len(data_quality.flags)} flag(s), "
            f"missing {len(data_quality.missing_inputs)}, "
            f"stale {len(data_quality.stale_inputs)}."
        )
    add(
        "limitations",
        status="available",
        summary=(
            "Educational only; no investment advice, price prediction or "
            "ranking. Primary price provider is not yet licensed, so "
            "price-based figures may be not available and the raw close "
            "is withheld. Pakistan (PSX) data is not licensed: no free "
            "academic access was granted and scraping is not permitted "
            "without authorisation, so PSX figures stay not available. "
            "Segment, ownership, management and exposure data have no "
            "authorised source connected." + quality
        ),
        freshness=latest_period,
    )

    # 22 methodology
    add(
        "methodology",
        status="available",
        summary=(
            "Deterministic pipeline: validated statements, formula "
            "metrics with Evidence records, rule findings against "
            "configured thresholds, peer median and range only. Annual, "
            "quarterly and cumulative periods are never mixed; monetary "
            "values in different currencies are never converted with an "
            "invented rate; unavailable figures fail closed with a reason. "
            f"Methodology catalogue v{METHODOLOGY_CATALOGUE_VERSION} "
            "(config/methodology_catalogue.yaml) records every formula, "
            "worked example, adaptation and reference status."
        ),
        evidence_refs=_evidence_refs(computed) + list(METHODOLOGY_REFERENCES),
        freshness=latest_period,
    )

    # 23 references: figure/statement sources plus the same versioned
    # methodology references the product and docs cite (P04-046), with
    # blocked book edition/pages named as a gap, never filled in.
    refs = _evidence_refs(list(metrics))
    for stmt in statements:
        url, _status, reason = resolve_source_link(
            provider=stmt.provider,
            filing_reference=stmt.filing_reference,
            issuer_id=(company.external_ids.get("sec_cik", "") if company else ""),
        )
        suffix = url if url else f"(no permitted source link: {reason})"
        refs.append(f"{stmt.provider} {stmt.filing_type} {stmt.filing_reference} {suffix}")
    refs = sorted(set(refs))
    add(
        "references",
        status="available",
        summary=(
            f"{len(set(refs))} source reference(s) behind the figures above; "
            f"methodology catalogue v{METHODOLOGY_CATALOGUE_VERSION} references "
            "below carry their verification status"
        ),
        evidence_refs=sorted(set(refs)) + list(METHODOLOGY_REFERENCES),
        freshness=latest_period,
    )

    order = {sid: index for index, (sid, _en, _ur, _k) in enumerate(SECTION_CATALOGUE)}
    sections.sort(key=lambda section: order[section.section_id])
    return sections
