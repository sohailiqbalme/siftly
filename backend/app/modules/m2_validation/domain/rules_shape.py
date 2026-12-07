"""Tier 1 validation rules (VAL-001..VAL-004): shape, schema, types, and canonical linkage."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from app.contracts.canonical import Company, FinancialStatement, Instrument, PriceBar, QualityFlag


@dataclass(frozen=True)
class StatementCandidate:
    """Statement contract paired with its underlying canonical row ID when available."""

    row_id: str
    statement: FinancialStatement


@dataclass(frozen=True)
class PriceBarCandidate:
    """PriceBar contract paired with its underlying canonical row ID when available."""

    row_id: str
    price_bar: PriceBar


def _has_finite_decimal_items(items: Mapping[str, Decimal]) -> list[str]:
    bad_keys: list[str] = []
    for key, value in items.items():
        if not isinstance(value, Decimal) or not value.is_finite():
            bad_keys.append(key)
    return bad_keys


def rule_val_001_company_shape(
    company: Company | Mapping[str, object],
) -> tuple[Company | None, list[QualityFlag]]:
    """VAL-001: Verify Company conforms to its canonical contract."""
    if isinstance(company, Company):
        return company, []
    try:
        validated = Company.model_validate(dict(company))
        return validated, []
    except ValidationError as exc:
        return None, [
            QualityFlag(
                code="INVALID_COMPANY_SHAPE",
                severity="error",
                field="company",
                reason=f"Company failed contract shape validation: {exc.errors()[0]['msg']}",
            )
        ]


def rule_val_002_statement_shape(
    raw: FinancialStatement | Mapping[str, object],
    *,
    label: str | None = None,
) -> tuple[FinancialStatement | None, list[QualityFlag]]:
    """VAL-002: Verify FinancialStatement conforms to contract (Decimal items, UTC filed_at)."""
    flags: list[QualityFlag] = []
    stmt: FinancialStatement | None = None
    if isinstance(raw, FinancialStatement):
        stmt = raw
    else:
        payload = dict(raw)
        raw_items = payload.get("items")
        if isinstance(raw_items, Mapping):
            coerced_items: dict[str, Decimal] = {}
            for key, item_val in raw_items.items():
                if isinstance(item_val, bool) or isinstance(item_val, float):
                    flags.append(
                        QualityFlag(
                            code="INVALID_STATEMENT_SHAPE",
                            severity="error",
                            field=f"items.{key}",
                            reason=f"Statement item '{key}' uses forbidden non-Decimal type.",
                        )
                    )
                    continue
                if isinstance(item_val, Decimal):
                    coerced_items[str(key)] = item_val
                    continue
                try:
                    coerced_items[str(key)] = Decimal(str(item_val))
                except InvalidOperation:
                    flags.append(
                        QualityFlag(
                            code="INVALID_STATEMENT_SHAPE",
                            severity="error",
                            field=f"items.{key}",
                            reason=f"Statement item '{key}' could not be parsed as Decimal.",
                        )
                    )
            if flags:
                return None, flags
            payload["items"] = coerced_items
        try:
            stmt = FinancialStatement.model_validate(payload)
        except ValidationError as exc:
            target = label or str(payload.get("statement_id") or "financial_statement")
            return None, [
                QualityFlag(
                    code="INVALID_STATEMENT_SHAPE",
                    severity="error",
                    field=f"statement:{target}",
                    reason=f"Statement failed contract validation: {exc.errors()[0]['msg']}",
                )
            ]

    bad_keys = _has_finite_decimal_items(stmt.items)
    for key in bad_keys:
        flags.append(
            QualityFlag(
                code="INVALID_STATEMENT_SHAPE",
                severity="error",
                field=f"statement:{stmt.statement_id}.items.{key}",
                reason=f"Statement item '{key}' must be a finite Decimal.",
            )
        )
    return (None, flags) if flags else (stmt, [])


def rule_val_003_price_bar_shape(
    raw: PriceBar | Mapping[str, object],
    *,
    label: str | None = None,
) -> tuple[PriceBar | None, list[QualityFlag]]:
    """VAL-003: Verify PriceBar conforms to contract (Decimal OHLC, non-negative volume)."""
    if isinstance(raw, PriceBar):
        for name, val in (
            ("open", raw.open),
            ("high", raw.high),
            ("low", raw.low),
            ("close", raw.close),
        ):
            if not val.is_finite():
                return None, [
                    QualityFlag(
                        code="INVALID_PRICE_BAR_SHAPE",
                        severity="error",
                        field=f"price_bar.{name}",
                        reason=f"PriceBar '{name}' must be a finite Decimal.",
                    )
                ]
        return raw, []

    payload = dict(raw)
    for ohlc_field in ("open", "high", "low", "close"):
        raw_val = payload.get(ohlc_field)
        if isinstance(raw_val, (bool, float)):
            return None, [
                QualityFlag(
                    code="INVALID_PRICE_BAR_SHAPE",
                    severity="error",
                    field=f"price_bar.{ohlc_field}",
                    reason=f"PriceBar '{ohlc_field}' cannot be bool or float.",
                )
            ]
    try:
        bar = PriceBar.model_validate(payload)
    except ValidationError as exc:
        target = label or str(payload.get("trade_date") or "price_bar")
        msg = exc.errors()[0]["msg"]
        code = (
            "INVALID_PRICE_BOUNDS"
            if "non-negative" in msg or "high >=" in msg
            else ("INVALID_PRICE_BAR_SHAPE")
        )
        return None, [
            QualityFlag(
                code=code,
                severity="error",
                field=f"price_bar:{target}",
                reason=f"PriceBar failed validation: {msg}",
            )
        ]
    return bar, []


def rule_val_004_canonical_linkage(
    company: Company,
    *,
    market_codes: set[str],
    instruments: Sequence[Instrument],
    exchange_to_market: Mapping[str, str],
    statements: Sequence[FinancialStatement],
    price_bars: Sequence[PriceBar],
) -> tuple[list[QualityFlag], set[str], set[str]]:
    """VAL-004: Verify Market, Exchange, Instrument, Statement, and PriceBar FK links."""
    flags: list[QualityFlag] = []
    bad_statement_ids: set[str] = set()
    bad_bar_keys: set[str] = set()

    if company.market_code not in market_codes:
        flags.append(
            QualityFlag(
                code="ORPHAN_CANONICAL_LINK",
                severity="error",
                field="company.market_code",
                reason=f"Company market_code '{company.market_code}' not found in markets.",
            )
        )

    instrument_ids: set[str] = set()
    for inst in instruments:
        if inst.company_id != company.company_id:
            flags.append(
                QualityFlag(
                    code="ORPHAN_CANONICAL_LINK",
                    severity="error",
                    field=f"instrument:{inst.instrument_id}",
                    reason=(
                        f"Instrument '{inst.instrument_id}' company_id '{inst.company_id}' "
                        f"differs from '{company.company_id}'."
                    ),
                )
            )
        else:
            instrument_ids.add(inst.instrument_id)

        ex_market = exchange_to_market.get(inst.exchange_mic)
        if ex_market is None:
            flags.append(
                QualityFlag(
                    code="ORPHAN_CANONICAL_LINK",
                    severity="error",
                    field=f"instrument:{inst.instrument_id}.exchange_mic",
                    reason=f"Exchange MIC '{inst.exchange_mic}' not found in exchanges.",
                )
            )
        elif ex_market != company.market_code:
            flags.append(
                QualityFlag(
                    code="ORPHAN_CANONICAL_LINK",
                    severity="error",
                    field=f"instrument:{inst.instrument_id}.exchange_mic",
                    reason=(
                        f"Exchange '{inst.exchange_mic}' belongs to market '{ex_market}', "
                        f"not company market '{company.market_code}'."
                    ),
                )
            )

    for stmt in statements:
        if stmt.company_id != company.company_id:
            bad_statement_ids.add(stmt.statement_id)
            flags.append(
                QualityFlag(
                    code="ORPHAN_CANONICAL_LINK",
                    severity="error",
                    field=f"statement:{stmt.statement_id}",
                    reason=(
                        f"Statement '{stmt.statement_id}' company_id '{stmt.company_id}' "
                        f"does not match '{company.company_id}'."
                    ),
                )
            )

    for bar in price_bars:
        bar_key = f"{bar.instrument_id}:{bar.trade_date.isoformat()}:{bar.provider}"
        if bar.company_id != company.company_id or bar.instrument_id not in instrument_ids:
            bad_bar_keys.add(bar_key)
            flags.append(
                QualityFlag(
                    code="ORPHAN_CANONICAL_LINK",
                    severity="error",
                    field=f"price_bar:{bar_key}",
                    reason=(
                        f"PriceBar on {bar.trade_date.isoformat()} references unlinked "
                        f"company '{bar.company_id}' or instrument '{bar.instrument_id}'."
                    ),
                )
            )

    return flags, bad_statement_ids, bad_bar_keys
