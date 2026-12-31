# m5_peers — peer cohort selection with reasons (FR-7, Phase 05).
"""Pure cohort selection: candidate descriptors in, decisions out, no I/O.

Automatic inclusion requires a known sector equal to the target's and
the same financial/non-financial class (config/peers.yaml). Every other
candidate is listed as excluded with its reason — never silently
dropped, never padded. Ordering of included peers is by selection
criteria closeness (fiscal month distance, market match, revenue-size
closeness) then company id; no metric value is read, so the order can
never be a performance ranking.

Criteria that the stored data cannot prove stay honest: segment mix is
assessed from stored segment revenue shares when both sides carry them
and is `not_available` otherwise (never estimated), accounting basis is
read from the exact
source concepts recorded on statements (`us-gaap:`/`ifrs-full:`) and is
`unknown` when no concept was recorded, size compares latest annual
revenue only in the same currency (no FX rate is invented), geography
is the stored market code, and operating characteristics are the
sector class only — anything finer is not stored.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.contracts.canonical import Company
from app.contracts.peers import PeerCohortMember, PeerCriterion, PeerSuggestion
from app.modules.m5_peers.domain.peers_config import PeerPolicy, load_peer_policy

FINANCIAL_SECTOR = "Financials"


@dataclass(frozen=True)
class CandidateFacts:
    """Stored facts about one candidate used for criteria assessment."""

    company: Company
    ticker: str = ""
    # Latest annual revenue + its currency/period, when a validated
    # annual statement reports it; None means honestly unknown.
    revenue: Decimal | None = None
    revenue_currency: str = ""
    # "US GAAP" / "IFRS" / "mixed" from recorded source concepts, else "".
    accounting_basis: str = ""
    # Segment revenue shares (name, share of segment total) from the
    # latest annual statement's `segment:<name>` items; empty when no
    # segment revenue is stored.
    segment_shares: tuple[tuple[str, Decimal], ...] = ()


def is_financial(sector: str) -> bool:
    """True for the Financials sector class (exact stored label)."""
    return sector.strip() == FINANCIAL_SECTOR


def _known_sector(sector: str) -> bool:
    return sector.strip().lower() not in ("", "unknown")


def assess_criteria(
    target: CandidateFacts, candidate: CandidateFacts, policy: PeerPolicy
) -> list[PeerCriterion]:
    """Assess every Phase 05 criterion for one candidate against target."""
    t, c = target.company, candidate.company
    criteria: list[PeerCriterion] = []

    if not _known_sector(c.sector) or not _known_sector(t.sector):
        criteria.append(
            PeerCriterion(
                criterion="industry",
                status="unknown",
                detail=f"sector target {t.sector!r}, candidate {c.sector!r}",
            )
        )
    elif c.sector == t.sector:
        criteria.append(
            PeerCriterion(criterion="industry", status="matched", detail=f"sector {c.sector}")
        )
    else:
        criteria.append(
            PeerCriterion(
                criterion="industry",
                status="different",
                detail=f"sector target {t.sector}, candidate {c.sector}",
            )
        )

    if target.segment_shares and candidate.segment_shares:
        target_shares = dict(target.segment_shares)
        candidate_shares = dict(candidate.segment_shares)
        overlap = sum(
            min(target_shares.get(name, Decimal(0)), candidate_shares.get(name, Decimal(0)))
            for name in set(target_shares) | set(candidate_shares)
        )
        matched = overlap >= policy.segment_overlap_min
        criteria.append(
            PeerCriterion(
                criterion="segment_mix",
                status="matched" if matched else "different",
                detail=(
                    f"segment revenue overlap {overlap:.2f} "
                    f"(matched at {policy.segment_overlap_min}); "
                    f"target segments {sorted(target_shares)}, "
                    f"candidate segments {sorted(candidate_shares)}"
                ),
            )
        )
    else:
        missing = (
            "target and candidate"
            if not target.segment_shares and not candidate.segment_shares
            else "target"
            if not target.segment_shares
            else "candidate"
        )
        criteria.append(
            PeerCriterion(
                criterion="segment_mix",
                status="not_available",
                detail=(
                    f"segment revenue mix is not stored for {missing}; "
                    "not estimated and not claimed matched"
                ),
            )
        )

    if (
        target.revenue is None
        or candidate.revenue is None
        or target.revenue <= 0
        or candidate.revenue <= 0
    ):
        criteria.append(
            PeerCriterion(
                criterion="size_revenue",
                status="unknown",
                detail="latest annual revenue missing or non-positive on one side",
            )
        )
    elif target.revenue_currency != candidate.revenue_currency:
        criteria.append(
            PeerCriterion(
                criterion="size_revenue",
                status="unknown",
                detail=(
                    f"revenue currencies differ ({target.revenue_currency} vs "
                    f"{candidate.revenue_currency}); no conversion rate is invented"
                ),
            )
        )
    else:
        ratio = max(target.revenue, candidate.revenue) / min(target.revenue, candidate.revenue)
        matched = ratio <= Decimal(policy.size_revenue_factor)
        criteria.append(
            PeerCriterion(
                criterion="size_revenue",
                status="matched" if matched else "different",
                detail=(
                    f"annual revenue ratio {ratio:.2f}x in {target.revenue_currency} "
                    f"(matched within {policy.size_revenue_factor}x)"
                ),
            )
        )

    criteria.append(
        PeerCriterion(
            criterion="geography",
            status="matched" if c.market_code == t.market_code else "different",
            detail=f"market target {t.market_code}, candidate {c.market_code}",
        )
    )

    month_diff = abs(c.fiscal_year_end_month - t.fiscal_year_end_month)
    month_diff = min(month_diff, 12 - month_diff)
    criteria.append(
        PeerCriterion(
            criterion="fiscal_dates",
            status="matched" if month_diff == 0 else "different",
            detail=(
                f"fiscal year-end month target {t.fiscal_year_end_month}, "
                f"candidate {c.fiscal_year_end_month}"
            ),
        )
    )

    if (
        not target.accounting_basis
        or not candidate.accounting_basis
        or "mixed" in (target.accounting_basis, candidate.accounting_basis)
    ):
        criteria.append(
            PeerCriterion(
                criterion="accounting_basis",
                status="unknown",
                detail=(
                    "source-concept basis not recorded on one side"
                    if not target.accounting_basis or not candidate.accounting_basis
                    else "mixed source-concept bases recorded; basis not proven single"
                ),
            )
        )
    elif target.accounting_basis == candidate.accounting_basis:
        criteria.append(
            PeerCriterion(
                criterion="accounting_basis",
                status="matched",
                detail=f"basis {candidate.accounting_basis}",
            )
        )
    else:
        criteria.append(
            PeerCriterion(
                criterion="accounting_basis",
                status="different",
                detail=(
                    f"basis target {target.accounting_basis}, "
                    f"candidate {candidate.accounting_basis}"
                ),
            )
        )

    same_class = is_financial(c.sector) == is_financial(t.sector)
    criteria.append(
        PeerCriterion(
            criterion="operating_characteristics",
            status="matched"
            if same_class and _known_sector(c.sector)
            else "different"
            if _known_sector(c.sector)
            else "unknown",
            detail=(
                "both financial companies"
                if same_class and is_financial(t.sector)
                else "both non-financial companies"
                if same_class
                else "financial vs non-financial operating model"
            ),
        )
    )
    return criteria


def _exclusion_reasons(
    target: CandidateFacts, candidate: CandidateFacts, policy: PeerPolicy
) -> list[str]:
    """Hard automatic-selection exclusions; empty means includable."""
    t, c = target.company, candidate.company
    reasons: list[str] = []
    if c.company_id == t.company_id:
        reasons.append("candidate is the target company itself; the subject is excluded")
    if not _known_sector(t.sector):
        reasons.append("target sector is Unknown, so no peer can be shown comparable")
    elif not _known_sector(c.sector):
        reasons.append("candidate sector is Unknown, so sector applicability cannot be proven")
    elif c.sector != t.sector:
        reasons.append(f"different industry/sector ({c.sector} vs target {t.sector})")
    if (
        policy.separate_financial_sector
        and _known_sector(c.sector)
        and _known_sector(t.sector)
        and is_financial(c.sector) != is_financial(t.sector)
    ):
        reasons.append("financial vs non-financial companies are not pooled in one median")
    return reasons


def _closeness_key(
    target: CandidateFacts, candidate: CandidateFacts
) -> tuple[int, int, Decimal, str]:
    """Selection-criteria closeness only; never a metric/performance order."""
    t, c = target.company, candidate.company
    month_diff = abs(c.fiscal_year_end_month - t.fiscal_year_end_month)
    month_diff = min(month_diff, 12 - month_diff)
    market_diff = 0 if c.market_code == t.market_code else 1
    if (
        target.revenue is not None
        and candidate.revenue is not None
        and target.revenue > 0
        and candidate.revenue > 0
        and target.revenue_currency == candidate.revenue_currency
    ):
        ratio = max(target.revenue, candidate.revenue) / min(target.revenue, candidate.revenue)
    else:
        ratio = Decimal("999999")
    return (month_diff, market_diff, ratio, c.company_id)


def _member(
    candidate: CandidateFacts,
    *,
    included: bool,
    reasons: list[str],
    criteria: list[PeerCriterion],
) -> PeerCohortMember:
    company = candidate.company
    return PeerCohortMember(
        company_id=company.company_id,
        ticker=candidate.ticker,
        name=company.name,
        sector=company.sector,
        market_code=company.market_code,
        included=included,
        reasons=reasons,
        criteria=criteria,
    )


def select_automatic_cohort(
    target: CandidateFacts,
    candidates: list[CandidateFacts],
    *,
    policy: PeerPolicy | None = None,
) -> PeerSuggestion:
    """Select the automatic cohort with inclusion/exclusion reasons.

    Includable candidates beyond the configured cap are excluded with
    that reason named; the cap is selection size, not a quality claim.
    """
    policy = policy or load_peer_policy()
    assessed: list[tuple[CandidateFacts, list[str], list[PeerCriterion]]] = []
    seen: set[str] = set()
    for candidate in candidates:
        criteria = assess_criteria(target, candidate, policy)
        reasons = _exclusion_reasons(target, candidate, policy)
        if candidate.company.company_id in seen:
            reasons.append("duplicate candidate entry; counted once only")
        seen.add(candidate.company.company_id)
        assessed.append((candidate, reasons, criteria))

    includable = [item for item in assessed if not item[1]]
    includable.sort(key=lambda item: _closeness_key(target, item[0]))
    included_ids = [item[0].company.company_id for item in includable[: policy.max_auto_peers]]
    included_set = set(included_ids)

    members: list[PeerCohortMember] = []
    for candidate, reasons, criteria in assessed:
        company_id = candidate.company.company_id
        if company_id in included_set:
            matched = [c.criterion for c in criteria if c.status == "matched"]
            members.append(
                _member(
                    candidate,
                    included=True,
                    reasons=[
                        "same sector as target"
                        + (f"; matched criteria: {', '.join(matched)}" if matched else "")
                    ],
                    criteria=criteria,
                )
            )
        elif not reasons:
            members.append(
                _member(
                    candidate,
                    included=False,
                    reasons=[
                        f"beyond the automatic cohort cap of {policy.max_auto_peers} "
                        "companies (selection size only, not a quality judgement)"
                    ],
                    criteria=criteria,
                )
            )
        else:
            members.append(_member(candidate, included=False, reasons=reasons, criteria=criteria))
    # Included first in selection order, then excluded by company id:
    # deterministic display, still no metric ordering anywhere.
    order = {company_id: index for index, company_id in enumerate(included_ids)}
    members.sort(key=lambda m: (0, order[m.company_id], "") if m.included else (1, 0, m.company_id))
    reason = ""
    if not included_ids:
        reason = (
            "no stored company shares the target sector with a proven sector; "
            "the cohort is not padded with other-sector companies"
        )
    elif len(included_ids) < policy.min_peers:
        reason = (
            f"only {len(included_ids)} automatic peer(s) found; at least "
            f"{policy.min_peers} eligible peers are needed for a median"
        )
    return PeerSuggestion(
        target_company_id=target.company.company_id,
        included_company_ids=included_ids,
        members=members,
        reason=reason,
    )


def manual_cohort(
    target: CandidateFacts,
    selected: list[CandidateFacts],
    *,
    policy: PeerPolicy | None = None,
) -> list[PeerCohortMember]:
    """Cohort record for a manual selection: user choice, criteria shown.

    Manual peers are included because the user selected them; criteria
    differences are recorded, and per-metric eligibility (including the
    financial/non-financial rule) is still applied per metric.
    """
    policy = policy or load_peer_policy()
    return [
        _member(
            candidate,
            included=True,
            reasons=["selected manually by the user"],
            criteria=assess_criteria(target, candidate, policy),
        )
        for candidate in selected
    ]
