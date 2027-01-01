"""Reported statement line items the assistant can answer directly.

One job: the catalogue of filing line items (revenue, net income,
total assets, ...) a question can ask for by name, with their English
and Urdu labels and the phrases users type for them. These are not
metrics: no formula runs. The value shown is the reported figure
copied from the verified Evidence inputs of the period's metric
results (``current.<item>``), never derived from other lines — a
missing line stays not available (D9(b): no line is derived).

Only items the pipeline stores as reported lines are listed. The raw
share price is never a line item (D99, non-display licence), and no
item is a sum of others (there is no "total debt" here, because no
filing line reports it under that name in the stored items).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

ItemKind = Literal["money", "per_share", "count"]


@dataclass(frozen=True)
class LineItem:
    """One reported line: stored item key, labels, and question phrases."""

    key: str
    label_en: str
    label_ur: str
    phrases: tuple[str, ...]
    kind: ItemKind = "money"

    def label(self, language: str) -> str:
        """The plain label in the answer language."""
        return self.label_ur if language == "ur" else self.label_en


# Catalogue order is only a tie-break; matching is longest phrase first,
# so "net income" wins over "income"-length phrases and "current
# assets" wins over "total assets"-length phrases where both appear.
LINE_ITEMS: tuple[LineItem, ...] = (
    LineItem(
        "revenue",
        "Revenue",
        "کل آمدنی",
        (
            "total revenue",
            "total sales",
            "revenue",
            "top line",
            "top-line",
            "topline",
            "sales revenue",
            "کل آمدنی",
            "آمدنی",
            "کل فروخت",
            "فروخت",
            "اوپر کی لائن",
            "farokht",
            "aamdani",
        ),
    ),
    LineItem(
        "net_income",
        "Net income",
        "خالص آمدنی",
        (
            "bottom-line profit",
            "bottom line profit",
            "bottom line",
            "net income",
            "net profit",
            "net earnings",
            "خالص آمدنی",
            "خالص منافع",
            "saaf munafa",
            "khalis munafa",
        ),
    ),
    LineItem(
        "gross_profit",
        "Gross profit",
        "مجموعی منافع",
        ("gross profit", "gross earnings", "مجموعی منافع", "majmooi munafa"),
    ),
    LineItem(
        "operating_income",
        "Operating income",
        "عملی آمدنی",
        ("operating income", "operating profit", "عملی آمدنی"),
    ),
    LineItem(
        "pre_tax_income",
        "Pre-tax income",
        "ٹیکس سے پہلے آمدنی",
        ("pre-tax income", "pretax income", "income before tax"),
    ),
    LineItem(
        "income_tax_expense",
        "Income tax expense",
        "آمدنی ٹیکس خرچ",
        (
            "income tax expense",
            "tax expense",
            "tax charge",
            "tax bill",
            "tax cost",
            "amount of tax",
            "ٹیکس خرچ",
            "ٹیکس کی رقم",
            "tax kharcha",
            "tax ki raqam",
            "income tax charged",
            "tax charged",
        ),
    ),
    LineItem(
        "cost_of_goods_sold",
        "Cost of goods sold",
        "فروخت شدہ اشیا کی لاگت",
        (
            "cost of goods sold",
            "cost of revenue",
            "cost of sales",
            "cogs",
            "cost of goods",
            "goods sold cost",
            "فروخت شدہ اشیا کی لاگت",
            "فروخت شدہ مال کی لاگت",
            "بیچی گئی اشیا کی لاگت",
            "maal ki laagat",
        ),
    ),
    LineItem(
        "total_assets",
        "Total assets",
        "کل اثاثے",
        (
            "total assets",
            "assets in total",
            "asset total",
            "value of assets",
            "total asset value",
            "کل اثاثے",
            "کل اثاثوں کی مالیت",
            "اثاثوں کی کل مالیت",
            "kul asase",
            "kul asason ki qeemat",
        ),
    ),
    LineItem(
        "current_assets",
        "Current assets",
        "موجودہ اثاثے",
        ("current assets", "موجودہ اثاثے"),
    ),
    LineItem(
        "total_liabilities",
        "Total liabilities",
        "کل واجبات",
        ("total liabilities", "کل واجبات"),
    ),
    LineItem(
        "current_liabilities",
        "Current liabilities",
        "موجودہ واجبات",
        (
            "current liabilities",
            "موجودہ واجبات",
            "maujooda wajbat",
            "mojooda wajbat",
            "qaleel mudati wajbat",
            "قلیل مدتی واجبات",
        ),
    ),
    LineItem(
        "cash_and_equivalents",
        "Cash and equivalents",
        "نقد اور مساوی",
        (
            "cash and equivalents",
            "cash and cash equivalents",
            "cash on hand",
            "cash held",
            "cash balance",
            "bank balance",
            "liquid funds",
            "cash resources",
            "بینک بیلنس",
            "نقد وسائل",
            "نقدی موجود",
            "naqdi mojood",
            "naqdi maujood",
            "نقدی",
            "کیش",
            "naqdi",
            "cash",
        ),
    ),
    LineItem(
        "long_term_debt",
        "Long-term debt",
        "طویل مدتی قرض",
        ("long-term debt", "long term debt", "طویل مدتی قرض"),
    ),
    LineItem(
        "short_term_debt",
        "Short-term debt",
        "قلیل مدتی قرض",
        ("short-term debt", "short term debt", "قلیل مدتی قرض"),
    ),
    LineItem(
        "shareholders_equity",
        "Shareholders' equity",
        "حصص داروں کی سرمایہ کاری",
        ("shareholders' equity", "shareholder equity", "total equity"),
    ),
    LineItem(
        "retained_earnings",
        "Retained earnings",
        "محفوظ منافع",
        (
            "retained earnings",
            "accumulated earnings",
            "earnings retained",
            "محفوظ منافع",
            "جمع شدہ منافع",
            "mahfooz munafa",
            "pichla munafa",
            "گزشتہ منافع",
            "پچھلا منافع",
        ),
    ),
    LineItem(
        "inventory",
        "Inventory",
        "انوینٹری",
        (
            "inventory",
            "انوینٹری",
            "ذخیرہ شدہ مال",
            "godam mein maal",
            "inventory ki qeemat",
            "فروخت کے لیے رکھا مال",
            "farokht ke liye rakha maal",
            "bikri ke liye rakha maal",
        ),
    ),
    LineItem(
        "trade_receivables",
        "Trade receivables",
        "تجارتی وصولیاں",
        (
            "trade receivables",
            "receivables",
            "تجارتی وصولیاں",
            "گاہکوں سے وصولیاں",
            "وصولیاں",
            "وصول ہونے والی رقم",
            "grahakon se wasooliyan",
            "wasooliyan",
            "tijarati wasooliyan",
            "uncollected amounts",
            "amounts owed by customers",
            "amounts owed by buyers",
        ),
    ),
    LineItem(
        "operating_expenses",
        "Operating expenses",
        "عملی اخراجات",
        ("operating expenses", "operating expense", "عملی اخراجات"),
    ),
    LineItem(
        "operating_cash_flow",
        "Operating cash flow",
        "عملی نقد بہاؤ",
        (
            "operating cash flow",
            "cash flow from operations",
            "عملی نقد بہاؤ",
            "آپریٹنگ کیش فلو",
            "عملی کیش فلو",
        ),
    ),
    LineItem(
        "interest_expense",
        "Interest expense",
        "سود کا خرچ",
        (
            "interest expense",
            "interest cost",
            "interest bill",
            "interest charge",
            "سود کا خرچ",
            "sood ka kharcha",
        ),
    ),
    LineItem(
        "capital_expenditure",
        "Capital expenditure",
        "سرمایہ جاتی اخراجات",
        ("capital expenditure", "capex", "سرمایہ جاتی اخراجات", "sarmaya jati kharch"),
    ),
    LineItem(
        "depreciation_and_amortisation",
        "Depreciation and amortisation",
        "فرسودگی",
        (
            "depreciation and amortisation",
            "depreciation and amortization",
            "depreciation",
            "amortisation",
            "amortization",
            "فرسودگی",
            "ghisawat",
        ),
    ),
    LineItem(
        "dividends_paid",
        "Dividends paid",
        "ادا شدہ منافع حصص",
        ("dividends paid", "dividend paid"),
    ),
    LineItem(
        "dividends_per_share",
        "Dividends per share",
        "فی حصص منافع",
        (
            "dividends per share",
            "dividend per share",
            "فی حصص منافع حصص",
            "فی حصص منافع",
            "har share par dividend",
            "share par dividend",
        ),
        kind="per_share",
    ),
    LineItem(
        "interest_bearing_debt",
        "Interest-bearing debt (reported total)",
        "سود والا قرض (رپورٹ شدہ کل)",
        ("interest-bearing debt", "interest bearing debt", "total borrowings"),
    ),
    LineItem(
        "investing_cash_flow",
        "Investing cash flow",
        "سرمایہ کاری نقد بہاؤ",
        ("investing cash flow", "cash flow from investing"),
    ),
    LineItem(
        "financing_cash_flow",
        "Financing cash flow",
        "مالی نقد بہاؤ",
        ("financing cash flow", "cash flow from financing"),
    ),
    LineItem(
        "earnings_per_share",
        "Earnings per share",
        "فی حصص آمدنی",
        ("earnings per share", "earning per share", "eps", "فی حصص آمدنی"),
        kind="per_share",
    ),
    LineItem(
        "shares_outstanding",
        "Shares outstanding",
        "جاری حصص",
        (
            "shares outstanding",
            "share count",
            "number of shares",
            "shares in issue",
            "shares issued",
            "total shares",
            "how many shares",
            "جاری حصص",
            "حصص کی تعداد",
            "kitne shares",
            "shares kitne",
            "hisson ki tadaad",
        ),
        kind="count",
    ),
)

_BY_KEY: dict[str, LineItem] = {item.key: item for item in LINE_ITEMS}


def line_item(key: str) -> LineItem:
    """The catalogue entry for a stored item key."""
    return _BY_KEY[key]


def _phrase_pattern(phrase: str) -> str:
    suffix = r"(?:وں|اں|یں|ؤں)?" if re.search(r"[\u0600-\u06FF]", phrase) else ""
    body = re.escape(phrase).replace(r"\ ", r"[\s\-]+")
    return r"(?<!\w)" + body + suffix + r"(?!\w)"


_PATTERN_CACHE: dict[str, re.Pattern[str]] = {}


def _compiled(phrase: str) -> re.Pattern[str]:
    pattern = _PATTERN_CACHE.get(phrase)
    if pattern is None:
        pattern = re.compile(_phrase_pattern(phrase))
        _PATTERN_CACHE[phrase] = pattern
    return pattern


def _contains_phrase(lowered: str, phrase: str) -> bool:
    return _compiled(phrase).search(lowered) is not None


def _blank_phrase(lowered: str, phrase: str) -> str:
    return _compiled(phrase).sub(lambda match: " " * len(match.group(0)), lowered)


def match_line_items(question: str) -> tuple[str, ...]:
    """Return the line-item keys named in the question, longest phrase first.

    Matched phrases are blanked out so a shorter phrase inside a longer
    one cannot also match ("net income" does not also match a shorter
    income phrase). The caller only consults this when no metric
    matched, so "net margin" and "revenue growth" stay metric
    questions and never become line-item questions.
    """
    lowered = question.lower()
    # Cash-flow wording is a period flow, not the cash balance line:
    # blank every flow phrase (plural included) and the action phrases
    # ("cash did operations generate") so the bare "cash" phrase can
    # never claim a flow question. The balance is asked as "cash on
    # hand / held at year end", which stays matchable below.
    for flow_phrase in (
        "cash flows",
        "cash flow",
        "cashflows",
        "cashflow",
        "cash generated by operations",
        "cash generated from operations",
        "cash did operations generate",
        "operations generate",
        "operations generated",
        "generated by operations",
        "cash from operations",
        "آپریٹنگ کیش فلو",
        "کیش فلو",
        "نقد بہاؤ",
        "آزاد نقد بہاؤ",
        "عملی نقد بہاؤ",
    ):
        lowered = _blank_phrase(lowered, flow_phrase)
    phrases = sorted(
        ((phrase, item.key) for item in LINE_ITEMS for phrase in item.phrases),
        key=lambda pair: len(pair[0]),
        reverse=True,
    )
    matched: list[str] = []
    remaining = lowered
    for phrase, key in phrases:
        if key in matched:
            continue
        if _contains_phrase(remaining, phrase):
            matched.append(key)
            remaining = _blank_phrase(remaining, phrase)
    return tuple(matched)
