# m3_analysis — metric registry: config/metrics.yaml names/groups plus units and formulas.

import re
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from app.core.config import load_domain_config
from app.modules.m3_analysis.domain import (
    cash_flow,
    efficiency,
    growth,
    leverage,
    liquidity,
    named_models,
    profitability,
    valuation,
)
from app.modules.m3_analysis.domain.inputs import FormulaInputs

FormulaFunction = Callable[[FormulaInputs], Decimal]

METRIC_UNITS: dict[str, str] = {
    "MET-001": "ratio",
    "MET-002": "ratio",
    "MET-003": "ratio",
    "MET-004": "ratio",
    "MET-005": "ratio",
    "MET-006": "ratio",
    "MET-007": "ratio",
    "MET-008": "ratio",
    "MET-009": "x",
    "MET-010": "x",
    "MET-011": "x",
    "MET-012": "x",
    "MET-013": "x",
    # "currency" means: the statement's own currency, substituted when the
    # result is built (outcome.py). Never hard-code USD here — a non-USD
    # statement would be labelled with the wrong money.
    "MET-014": "currency",
    "MET-015": "currency",
    "MET-016": "ratio",
    "MET-017": "x",
    "MET-018": "x",
    "MET-019": "x",
    "MET-020": "x",
    "MET-021": "x",
    "MET-022": "x",
    "MET-023": "ratio",
    "MET-024": "points",
    "MET-025": "points",
    "MET-026": "ratio",
}

FORMULA_TEXT: dict[str, str] = {
    "MET-001": "(Revenue this period - Revenue last period) / Revenue last period",
    "MET-002": "(Net income this period - Net income last period) / Net income last period",
    "MET-003": "Gross profit / Revenue",
    "MET-004": "Operating income (EBIT) / Revenue",
    "MET-005": "Net income / Revenue",
    "MET-006": "Net income / Average shareholders' equity",
    "MET-007": "Net income / Average total assets",
    "MET-008": "NOPAT / Invested capital, where NOPAT = EBIT x (1 - tax rate) "
    "and Invested capital = Equity + Interest-bearing debt",
    "MET-009": "Current assets / Current liabilities",
    "MET-010": "(Current assets - Inventory) / Current liabilities",
    "MET-011": "Interest-bearing debt / Shareholders' equity",
    "MET-012": "Interest-bearing debt / Total assets",
    "MET-013": "EBIT / Interest expense",
    "MET-014": "Operating cash flow, taken from the cash flow statement (provider value)",
    "MET-015": "Operating cash flow - Capital spending (capex)",
    "MET-016": "Free cash flow / Revenue",
    "MET-017": "Revenue / Average total assets",
    "MET-018": "Cost of goods sold / Average inventory",
    "MET-019": "Revenue / Average trade receivables",
    "MET-020": "Share price / Earnings per share, where Earnings per share = "
    "Net income / Shares outstanding",
    "MET-021": "Share price / Book value per share, where Book value per share = "
    "Equity / Shares outstanding",
    "MET-022": "Enterprise value / EBITDA, where Enterprise value = Market value of "
    "shares + Debt - Cash and EBITDA = EBIT + Depreciation and amortisation",
    "MET-023": "Dividend per share / Share price",
    "MET-024": "Piotroski F-Score: sum of 9 signals (Piotroski, 2000)",
    "MET-025": "Altman Z-Score: Z = 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 1.0*X5 (Altman, 1968)",
    "MET-026": "(Net income - Operating cash flow) / Average total assets (Sloan, 1996)",
}

METRIC_FUNCTIONS: dict[str, FormulaFunction] = {
    "MET-001": growth.calculate_revenue_growth,
    "MET-002": growth.calculate_net_income_growth,
    "MET-003": profitability.calculate_gross_margin,
    "MET-004": profitability.calculate_operating_margin,
    "MET-005": profitability.calculate_net_margin,
    "MET-006": profitability.calculate_return_on_equity,
    "MET-007": profitability.calculate_return_on_assets,
    "MET-008": profitability.calculate_return_on_invested_capital,
    "MET-009": liquidity.calculate_current_ratio,
    "MET-010": liquidity.calculate_quick_ratio,
    "MET-011": leverage.calculate_debt_to_equity,
    "MET-012": leverage.calculate_debt_to_assets,
    "MET-013": leverage.calculate_interest_coverage,
    "MET-014": cash_flow.calculate_operating_cash_flow,
    "MET-015": cash_flow.calculate_free_cash_flow,
    "MET-016": cash_flow.calculate_free_cash_flow_margin,
    "MET-017": efficiency.calculate_asset_turnover,
    "MET-018": efficiency.calculate_inventory_turnover,
    "MET-019": efficiency.calculate_receivables_turnover,
    "MET-020": valuation.calculate_price_to_earnings,
    "MET-021": valuation.calculate_price_to_book,
    "MET-022": valuation.calculate_ev_to_ebitda,
    "MET-023": valuation.calculate_dividend_yield,
    "MET-024": named_models.calculate_piotroski_f_score,
    "MET-025": named_models.calculate_altman_z_score,
    "MET-026": named_models.calculate_sloan_accrual_ratio,
}


_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")


@lru_cache(maxsize=1)
def formula_version() -> str:
    """The formula version from config/metrics.yaml (single source, AUD-029).

    Recorded on every MetricResult/Evidence; a malformed or missing
    version fails loudly instead of stamping results with a guess.
    """
    version = load_domain_config("metrics.yaml").get("version")
    if not isinstance(version, str) or not _VERSION_RE.match(version.strip()):
        raise ValueError(f"metrics.yaml version must look like MAJOR.MINOR.PATCH, got {version!r}")
    return version.strip()


@dataclass(frozen=True)
class MetricDefinition:
    """One catalogue metric: registry data plus the formula that calculates it."""

    metric_id: str
    name: str
    group: str
    unit: str
    formula: str
    exclude_sectors: tuple[str, ...]
    calculate: FormulaFunction


@lru_cache(maxsize=1)
def metric_definitions() -> tuple[MetricDefinition, ...]:
    """Load all 26 metric definitions from config/metrics.yaml (SSOT for names).

    Built once per process: the definitions never change at runtime. Call
    ``metric_definitions.cache_clear()`` in tests that change the registry
    inputs (config or the unit/formula tables) before calling this again.
    Units and formula text still live in METRIC_UNITS / FORMULA_TEXT below,
    but they are validated here against the metrics.yaml ids in both
    directions, so a code-side entry with no config entry (or vice versa)
    fails loudly at load instead of drifting silently.
    """
    cfg = load_domain_config("metrics.yaml")
    formula_version()  # fail closed on a malformed version before any result
    entries = cfg.get("metrics", [])
    if not isinstance(entries, list) or not entries:
        raise ValueError("metrics.yaml must carry a non-empty 'metrics' list")
    seen_ids: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or not str(entry.get("id", "")).strip():
            raise ValueError(f"metrics.yaml entry is malformed: {entry!r}")
        if str(entry["id"]) in seen_ids:
            raise ValueError(f"metrics.yaml duplicates metric {entry['id']}")
        seen_ids.add(str(entry["id"]))
        for text_key in ("name", "group"):
            if not str(entry.get(text_key, "")).strip():
                raise ValueError(f"metrics.yaml {entry['id']} needs a {text_key}")
        exclude = entry.get("exclude_sectors", [])
        if not isinstance(exclude, list) or not all(
            isinstance(item, str) and item.strip() for item in exclude
        ):
            raise ValueError(f"metrics.yaml {entry['id']} exclude_sectors must be sector names")
    yaml_ids = {str(entry["id"]) for entry in entries}
    extra_units = set(METRIC_UNITS) - yaml_ids
    extra_formulas = set(FORMULA_TEXT) - yaml_ids
    if extra_units or extra_formulas:
        raise ValueError(
            "Metric units/formula text with no metrics.yaml entry: "
            f"units={sorted(extra_units)} formulas={sorted(extra_formulas)}"
        )
    definitions: list[MetricDefinition] = []
    for entry in entries:
        metric_id = str(entry["id"])
        if metric_id not in METRIC_FUNCTIONS:
            raise ValueError(f"Metric {metric_id} in metrics.yaml has no formula function")
        if metric_id not in METRIC_UNITS or metric_id not in FORMULA_TEXT:
            raise ValueError(f"Metric {metric_id} in metrics.yaml has no unit or formula text")
        definitions.append(
            MetricDefinition(
                metric_id=metric_id,
                name=str(entry["name"]),
                group=str(entry["group"]),
                unit=METRIC_UNITS[metric_id],
                formula=FORMULA_TEXT[metric_id],
                exclude_sectors=tuple(str(s) for s in entry.get("exclude_sectors", [])),
                calculate=METRIC_FUNCTIONS[metric_id],
            )
        )
    missing = set(METRIC_FUNCTIONS) - {d.metric_id for d in definitions}
    if missing:
        raise ValueError(f"Formula functions with no metrics.yaml entry: {sorted(missing)}")
    return tuple(definitions)
