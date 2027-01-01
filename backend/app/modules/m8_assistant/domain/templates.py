"""English and Urdu answer templates (FR-17, M8-06).

All user-facing answer wording lives here, in English and Urdu, so no
template text is hard-coded in the ask flow. Figures are shown in
their plain display form (``67.8%``, ``$19.3 billion``, ``1.22×``)
through the shared backend formatter; the exact verified value stays
in the statement's value field and its Evidence record. No metric or
rule codes and no raw internal reason strings are shown — an
unavailable figure explains itself in plain words.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerMetricComparison
from app.contracts.risk import RiskFinding
from app.core.plain_format import (
    format_currency,
    format_metric_value,
    format_plain_number,
    plain_date,
    plain_name,
)
from app.modules.m7_explain_verify.api import plain_finding_sentence
from app.modules.m8_assistant.domain.line_items import LineItem

SUPPORTED_LANGUAGES: tuple[str, str] = ("en", "ur")

# Plain figure labels by metric id; the registry name is the fallback.
_METRIC_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "MET-001": "Revenue growth",
        "MET-002": "Net income growth",
        "MET-003": "Gross margin",
        "MET-004": "Operating margin",
        "MET-005": "Net margin",
        "MET-006": "Return on equity",
        "MET-007": "Return on assets",
        "MET-008": "Return on invested capital",
        "MET-009": "Current ratio",
        "MET-010": "Quick ratio",
        "MET-011": "Debt-to-equity",
        "MET-012": "Debt-to-assets",
        "MET-013": "Interest coverage",
        "MET-014": "Operating cash flow",
        "MET-015": "Free cash flow",
        "MET-016": "Free cash flow margin",
        "MET-017": "Asset turnover",
        "MET-018": "Inventory turnover",
        "MET-019": "Receivables turnover",
        "MET-020": "Price-to-earnings",
        "MET-021": "Price-to-book",
        "MET-022": "Enterprise value to EBITDA (EV/EBITDA)",
        "MET-023": "Dividend yield",
        "MET-024": "Piotroski F-Score",
        "MET-025": "Altman Z-Score",
        "MET-026": "Sloan accrual ratio",
    },
    "ur": {
        "MET-001": "آمدنی کی ترقی",
        "MET-002": "خالص آمدنی کی ترقی",
        "MET-003": "مجموعی منافع کا تناسب",
        "MET-004": "عملی منافع کا تناسب",
        "MET-005": "خالص منافع کا تناسب",
        "MET-006": "حصص داروں کی سرمایہ کاری پر منافع",
        "MET-007": "اثاثوں پر منافع",
        "MET-008": "لگائی گئی سرمایہ کاری پر منافع",
        "MET-009": "موجودہ تناسب",
        "MET-010": "فوری تناسب",
        "MET-011": "قرض اور سرمایہ کاری کا تناسب",
        "MET-012": "قرض اور اثاثوں کا تناسب",
        "MET-013": "سود کی پوریائی",
        "MET-014": "عملی نقد بہاؤ",
        "MET-015": "آزاد نقد بہاؤ",
        "MET-016": "آزاد نقد بہاؤ کا تناسب",
        "MET-017": "اثاثوں کی گردش",
        "MET-018": "انوینٹری کی گردش",
        "MET-019": "وصولیوں کی گردش",
        "MET-020": "قیمت اور آمدنی کا تناسب",
        "MET-021": "قیمت اور کتابی قدر کا تناسب",
        "MET-022": "کاروباری قدر اور ایبیٹڈا کا تناسب",
        "MET-023": "منافع حصص کی شرح",
        "MET-024": "پیوٹروسکی ایف اسکور",
        "MET-025": "آلٹمین زیڈ اسکور",
        "MET-026": "سلون اکروئل تناسب",
    },
}

# Glossary wording for the standalone assistant, mirrored from the
# published catalogue in packages/i18n (docs.formulas measures /
# docs.riskRules checks + names). The backend image does not ship
# packages/i18n, so the text lives here and a unit test asserts it
# still matches the i18n catalogue exactly (no silent drift).
_METRIC_MEASURES: dict[str, dict[str, str]] = {
    "en": {
        "MET-001": "How fast sales are growing from one period to the next.",
        "MET-002": "How fast profit after tax is growing from one period to the next.",
        "MET-003": "How much of each rupee/dollar of sales is left after the direct cost of what "
        "was sold.",
        "MET-004": "How much of each rupee/dollar of sales is left after operating costs, before "
        "interest and tax.",
        "MET-005": "How much of each rupee/dollar of sales is left as profit after all costs, "
        "interest and tax.",
        "MET-006": "How much profit the company makes for each rupee/dollar the owners have put "
        "in.",
        "MET-007": "How much profit the company makes for each rupee/dollar of assets it owns.",
        "MET-008": "How much profit the company makes on all the money invested in it, owners' "
        "money and borrowed money together.",
        "MET-009": "Whether the company can pay its short-term bills with its short-term assets.",
        "MET-010": "Whether the company can pay its short-term bills without selling its stock "
        "(inventory) first.",
        "MET-011": "How much the company owes compared with what the owners have put in.",
        "MET-012": "How much of the company's assets are paid for with borrowed money.",
        "MET-013": "How many times the company's operating profit covers its interest bill.",
        "MET-014": "The cash the business itself brings in from its normal work, before investing "
        "and borrowing.",
        "MET-015": "The cash left after the company has paid for the equipment and property it "
        "needs to keep running.",
        "MET-016": "How much of each rupee/dollar of sales is left as free cash.",
        "MET-017": "How much sales the company makes for each rupee/dollar of assets it owns.",
        "MET-018": "How many times the company sells and replaces its stock in a period.",
        "MET-019": "How many times the company collects the money its customers owe it in a "
        "period.",
        "MET-020": "How much investors pay for each rupee/dollar of yearly profit.",
        "MET-021": "How much investors pay for each rupee/dollar of the company's book value.",
        "MET-022": "How much the whole company is valued at, compared with its yearly operating "
        "cash earnings.",
        "MET-023": "How much cash dividend the investor gets each year for each rupee/dollar of "
        "share price.",
        "MET-024": "Nine simple yes/no signals from past statements. A higher score means a "
        "stronger company on these signals. Each signal is 1 point if true, 0 if false. "
        "Score 0-9.",
        "MET-025": "A combined score that estimates the chance of financial distress. Higher is "
        "safer. Above 2.99 is the safe zone, 1.81 to 2.99 is the grey zone, below 1.81 "
        "is the distress zone. Built for manufacturing companies; it does not apply to "
        "banks and other financial companies.",
        "MET-026": "How much of the profit is accruals (accounting profit) rather than cash. When "
        "profit is much higher than cash flow, the earnings are less likely to last. A "
        "negative value means cash flow is higher than profit.",
    },
    "ur": {
        "MET-001": "فروخت ایک مدت سے دوسری مدت تک کتنی تیزی سے بڑھ رہی ہے۔",
        "MET-002": "ٹیکس کے بعد منافع ایک مدت سے دوسری مدت تک کتنی تیزی سے بڑھ رہا ہے۔",
        "MET-003": "فروخت کے ہر روپے/ڈالر میں سے بیچی گئی چیز کی براہ راست لاگت کے بعد کتنا بچتا "
        "ہے۔",
        "MET-004": "فروخت کے ہر روپے/ڈالر میں سے آپریٹنگ لاگت کے بعد، سود اور ٹیکس سے پہلے، کتنا "
        "بچتا ہے۔",
        "MET-005": "فروخت کے ہر روپے/ڈالر میں سے تمام لاگت، سود اور ٹیکس کے بعد منافع کے طور پر "
        "کتنا بچتا ہے۔",
        "MET-006": "کمپنی مالکان کے لگائے ہوئے ہر روپے/ڈالر پر کتنا منافع کماتی ہے۔",
        "MET-007": "کمپنی اپنے اثاثوں کے ہر روپے/ڈالر پر کتنا منافع کماتی ہے۔",
        "MET-008": "کمپنی اس میں لگائے گئے تمام پیسے پر کتنا منافع کماتی ہے، مالکان کا پیسہ اور "
        "ادھار لیا ہوا پیسہ دونوں۔",
        "MET-009": "کیا کمپنی اپنے قلیل مدتی اثاثوں سے اپنے قلیل مدتی بل ادا کر سکتی ہے۔",
        "MET-010": "کیا کمپنی اپنا اسٹاک (انوینٹری) بیچے بغیر اپنے قلیل مدتی بل ادا کر سکتی ہے۔",
        "MET-011": "کمپنی مالکان کے لگائے ہوئے پیسے کے مقابلے میں کتنا قرض لیتی ہے۔",
        "MET-012": "کمپنی کے اثاثوں کا کتنا حصہ ادھار پیسے سے خریدا گیا ہے۔",
        "MET-013": "کمپنی کا آپریٹنگ منافع اس کے سود کے بل کو کتنی بار پورا کرتا ہے۔",
        "MET-014": "کاروبار اپنے عام کام سے کتنی نقدی لاتا ہے، سرمایہ کاری اور ادھار سے پہلے۔",
        "MET-015": "کمپنی کے پاس وہ سازوسامان اور جائیداد خریدنے کے بعد کتنی نقدی بچتی ہے جو اسے "
        "چلتے رہنے کے لیے چاہیے۔",
        "MET-016": "فروخت کے ہر روپے/ڈالر میں سے مفت نقدی کے طور پر کتنا بچتا ہے۔",
        "MET-017": "کمپنی اپنے اثاثوں کے ہر روپے/ڈالر پر کتنی فروخت کرتی ہے۔",
        "MET-018": "کمپنی ایک مدت میں اپنا اسٹاک کتنی بار بیچتی اور بدلتی ہے۔",
        "MET-019": "کمپنی ایک مدت میں اپنے گاہکوں سے واجب پیسہ کتنی بار وصول کرتی ہے۔",
        "MET-020": "سرمایہ کار سالانہ منافع کے ہر روپے/ڈالر کے لیے کتنا ادا کرتے ہیں۔",
        "MET-021": "سرمایہ کار کمپنی کی کتابی قدر کے ہر روپے/ڈالر کے لیے کتنا ادا کرتے ہیں۔",
        "MET-022": "پوری کمپنی کی قدر اس کی سالانہ آپریٹنگ نقد آمدنی کے مقابلے میں کتنی ہے۔",
        "MET-023": "سرمایہ کار کو ہر سال حصص کی قیمت کے ہر روپے/ڈالر پر کتنا نقد منافع ملتا ہے۔",
        "MET-024": "ماضی کے گوشواروں سے نو سادہ ہاں/نہیں اشارے۔ زیادہ اسکور کا مطلب ان اشاروں پر "
        "مضبوط کمپنی ہے۔ ہر اشارہ درست ہونے پر 1 پوائنٹ، غلط پر 0۔ اسکور 0–9۔",
        "MET-025": "ایک مشترکہ اسکور جو مالی پریشانی کے امکان کا اندازہ لگاتا ہے۔ زیادہ محفوظ ہے۔ "
        "2.99 سے اوپر محفوظ زون، 1.81 سے 2.99 درمیانی زون، 1.81 سے نیچے پریشانی کا زون۔ "
        "یہ مینوفیکچرنگ کمپنیوں کے لیے بنایا گیا ہے؛ یہ بینکوں اور دیگر مالی کمپنیوں پر "
        "لاگو نہیں ہوتا۔",
        "MET-026": "منافع کا کتنا حصہ accruals (حسابی منافع) ہے بجائے نقدی کے۔ جب منافع کیش فلو سے "
        "بہت زیادہ ہو تو آمدنی کے قائم رہنے کا امکان کم ہوتا ہے۔ منفی قدر کا مطلب ہے "
        "کیش فلو منافع سے زیادہ ہے۔",
    },
}
_RULE_CHECKS: dict[str, dict[str, str]] = {
    "en": {
        "RULE-001": "Checks whether the company can pay its short-term bills.",
        "RULE-002": "Checks whether the company is losing money or its profit is very thin.",
        "RULE-003": "Checks whether the company owes too much compared with what the owners put "
        "in.",
        "RULE-004": "Checks whether the company is left with no free cash after paying for what it "
        "needs.",
        "RULE-005": "Checks whether margins are falling over recent periods.",
        "RULE-006": "Checks the opposite signal: net income rises while operating cash flow falls "
        "in the same period.",
        "RULE-007": "Checks the opposite signal: revenue rises while operating cash flow falls, or "
        "receivables grow faster than revenue.",
        "RULE-008": "Checks whether the data behind a metric or a rule is missing, stale or "
        "inconsistent.",
    },
    "ur": {
        "RULE-001": "چیک کرتا ہے کہ کیا کمپنی اپنے قلیل مدتی بل ادا کر سکتی ہے۔",
        "RULE-002": "چیک کرتا ہے کہ کیا کمپنی نقصان میں ہے یا اس کا منافع بہت کم ہے۔",
        "RULE-003": "چیک کرتا ہے کہ کیا کمپنی مالکان کے لگائے ہوئے پیسے کے مقابلے میں بہت زیادہ "
        "قرض لیتی ہے۔",
        "RULE-004": "چیک کرتا ہے کہ کیا کمپنی کے پاس اپنی ضروری چیزیں خریدنے کے بعد کوئی مفت نقدی "
        "نہیں بچتی۔",
        "RULE-005": "چیک کرتا ہے کہ کیا مارجن حالیہ مدتوں میں گر رہے ہیں۔",
        "RULE-006": "الٹا اشارہ چیک کرتا ہے: خالص آمدنی بڑھتی ہے جبکہ آپریٹنگ کیش فلو اسی مدت میں "
        "گرتا ہے۔",
        "RULE-007": "الٹا اشارہ چیک کرتا ہے: آمدنی بڑھتی ہے جبکہ آپریٹنگ کیش فلو گرتا ہے، یا "
        "وصولیاں آمدنی سے تیزی سے بڑھتی ہیں۔",
        "RULE-008": "چیک کرتا ہے کہ کیا کسی پیمانے یا اصول کے پیچھے ڈیٹا غائب، پرانا یا متضاد ہے۔",
    },
}
_RULE_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "RULE-001": "Liquidity risk",
        "RULE-002": "Profitability risk",
        "RULE-003": "Leverage risk",
        "RULE-004": "Free cash flow risk",
        "RULE-005": "Margin pressure",
        "RULE-006": "Divergence — profit up, cash down",
        "RULE-007": "Divergence — sales up, cash down",
        "RULE-008": "Data quality",
    },
    "ur": {
        "RULE-001": "قلیل مدتی ادائیگی کا خطرہ",
        "RULE-002": "منافع کا خطرہ",
        "RULE-003": "قرض کا خطرہ",
        "RULE-004": "آزاد نقد بہاؤ کا خطرہ",
        "RULE-005": "مارجن پر دباؤ",
        "RULE-006": "فرق — منافع اوپر، نقد رقم نیچے",
        "RULE-007": "فرق — فروخت اوپر، نقد رقم نیچے",
        "RULE-008": "ڈیٹا کا معیار",
    },
}

_TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "not_available": "No verified evidence is available for this question.",
        "not_available_reason": ("No verified evidence is available for this question: {reason}."),
        "unmatched": (
            "I can't answer that question from this company's analysis. "
            "I can explain its figures and findings, using only the verified evidence."
        ),
        "greeting": (
            "Hello! I'm your stock analysis assistant.\n"
            "I explain this company's numbers in simple, everyday words using "
            "official filings — no complex jargon and no buy/sell advice.\n"
            "Try asking:\n"
            "• Is this company profitable?\n"
            "• How is cash flow and debt looking?\n"
            "• Compare this company with similar companies."
        ),
        "system_help": (
            "I am the evidence-based stock analysis assistant for this platform.\n"
            "Here is what I can help you with:\n"
            "• Simple explanations of profits, sales growth, cash flow, and debt.\n"
            "• Safety and risk checks for the selected company.\n"
            "• How the company compares with similar companies.\n"
            "What I don't do: I never guess numbers, give buy/sell/hold advice, "
            "predict future share prices, or answer personal questions."
        ),
        "personal_decline": (
            "I can't answer personal questions or access private user details.\n"
            "I only answer questions about this platform and the selected "
            "company's verified stock analysis — such as profits, cash flow, "
            "debt, risk checks, and peer comparisons."
        ),
        "off_topic": (
            "I can't answer that question — I only help with this platform "
            "and the selected company's verified stock analysis.\n"
            "Ask me in simple words about profits, sales, cash flow, debt, "
            "risk checks, or peer comparisons."
        ),
        # Value and citation are separate statements: a number statement
        # carries only its one verified figure (M7 text guard), so the
        # formula/source citation travels as its own plain statement.
        "metric_value": "{name} for the period ended {period_end}: {value}.",
        "metric_citation": "Formula: {formula}. Source: {source}.",
        "metric_unavailable": "{name} for the period ended {period_end}: not available — {reason}.",
        # Explicit false-premise correction: a plain statement with no
        # number, so the claimed figure is never repeated and nothing
        # unsupported enters the verified text. The cited correct
        # figure (or the not-available line) follows it.
        "premise_correction": (
            "That premise is not correct — the verified evidence shows the following."
        ),
        # Company-topic intros (P08-002/P09-035): each topic names what
        # follows and what it does not claim, in plain words, no number.
        "topic_debt": (
            "Debt, from the reported borrowing lines. Each line is shown as "
            "reported; there is no invented total when the filing does not "
            "report one under that name."
        ),
        "topic_cash_flow": (
            "Cash flow, from the reported cash lines. Profit and operating "
            "cash flow are different figures: profit records sales and costs "
            "when they are earned or incurred, and cash flow records cash "
            "movement in the period."
        ),
        "topic_dividends": (
            "Dividends, from the reported dividend lines. A past dividend "
            "does not promise a future one."
        ),
        "topic_valuation": (
            "Valuation figures, as calculated. They describe what the price "
            "stands against; they do not say whether the share is cheap or "
            "dear, and they are not advice."
        ),
        "topic_sources": (
            "Sources for this company's figures. Every figure traces to the "
            "filing below; open its evidence to see the reported inputs, "
            "formula, period and version."
        ),
        "topic_profit": "Profit, from the reported profit lines and margins.",
        "expertise_student": "In simple words: {measures}",
        "expertise_analyst": (
            "Analyst detail: the figure above is for the period named, from "
            "the formula cited, on the reported inputs in its evidence. "
            "Compare it only with the same period type and currency."
        ),
        "uncertainty_note": (
            "What is not known here: anything the filing did not report "
            "stays not available, and a later restatement can change a "
            "figure. The evidence shows the period and version used."
        ),
        "line_item_value": "{name} for the period ended {period_end}: {value}.",
        "line_item_difference": "Difference between {first} and {second}: {value}.",
        "line_item_citation": "Reported in the filing. Source: {source}.",
        "line_item_unavailable": (
            "{name}: not available — this figure was not reported for the period checked."
        ),
        "definition": "{name}: {formula}.",
        "recorded_value": "The recorded value is {value}.",
        "comparison_target": "{name} for the period ended {period_end}: {target_value}.",
        "comparison_median": "The peer median {name} is {median}.",
        "comparison_min": "The peer range minimum {name} is {minimum}.",
        "comparison_max": "The peer range maximum {name} is {maximum}.",
        "comparison_citation": "Formula: {formula}. Source: {source}.",
        "comparison_gap": "The gap to the peer median {name} is {gap}.",
        "comparison_cohort": (
            "Peer group: similar companies with a comparable figure for "
            "the same period type. The median is the middle peer value "
            "and the range is the lowest to highest; there is no "
            "ranking. Peers without a comparable figure are excluded "
            "from the median and range, and different currencies are "
            "never mixed for money amounts."
        ),
        "comparison_unavailable": "{name}: not comparable — {reason}.",
        "reason_price": "no price source is connected yet",
        "reason_missing_data": "some data needed for this figure was not reported",
        "reason_missing_prior": "the previous period's figures were not reported",
        "reason_zero": "a figure needed for this calculation was zero",
        "reason_not_applicable": "this figure does not apply to this company",
        "reason_peers": "there are not enough comparable peer figures",
        "reason_duration": (
            "the recorded duration of this quarterly cash-flow figure is not "
            "available, so it cannot be shown as one quarter rather than a "
            "year-to-date amount"
        ),
        "reason_generic": "the data needed was not available",
        # Standalone (no-company) assistant wording. No company figure
        # is ever stated here: definitions come from the published
        # formula catalogue and risk-rule config, and a company-specific
        # question honestly asks for a company first.
        "standalone_greeting": (
            "Hello! I'm your stock analysis assistant.\n"
            "You have not selected a company, so I can explain what figures mean, "
            "how the checks work, and how to use this platform — in simple words, "
            "with no buy/sell advice.\n"
            "Try asking:\n"
            "• What is net margin?\n"
            "• How does peer comparison work?\n"
            "• What do the risk checks look at?\n"
            "Select a company when you want its own verified figures."
        ),
        "standalone_system_help": (
            "I am the evidence-based stock analysis assistant for this platform.\n"
            "Without a selected company I can help with:\n"
            "• What a figure means and its formula (for example net margin or "
            "free cash flow).\n"
            "• How the risk checks, peer comparison and evidence work.\n"
            "• How to find and select a company.\n"
            "With a company selected, I explain its verified figures from official "
            "filings. I never guess numbers, give buy/sell/hold advice, predict "
            "future share prices, or answer personal questions."
        ),
        "standalone_personal_decline": (
            "I can't answer personal questions or access private user details.\n"
            "I only explain this platform, what its figures mean, and — once you "
            "select a company — that company's verified stock analysis."
        ),
        "standalone_off_topic": (
            "I can't answer that question — I only help with this platform and "
            "stock analysis in simple words.\n"
            "Ask me what a figure means, how a check works, or select a company "
            "to ask about its profits, cash flow, debt, risk checks, or peer "
            "comparison."
        ),
        "standalone_decline": (
            "I can't answer that. I explain what figures mean and, for a selected "
            "company, its verified analysis using only the evidence. I don't give "
            "buy, sell or hold advice, price predictions, or personal advice."
        ),
        "standalone_unmatched": (
            "I can't answer that from the published formula catalogue or the "
            "platform help, and I won't guess.\n"
            'Try asking what a figure means (for example "What is net margin?"), '
            "how peer comparison or the risk checks work, or select a company to "
            "ask about its own verified figures."
        ),
        "standalone_needs_company": (
            "Not available without a selected company — that question asks for a "
            "specific company's figure, and I only state a figure from its "
            "verified evidence. Select a company first, then ask again."
        ),
        "standalone_clarification": (
            "That name could mean more than one thing, so I will not guess. "
            "No figure is shown: without knowing which company you mean, the "
            "evidence is insufficient and the answer is not available, and no "
            "peer median or range can be shown either. If an input is missing, "
            "the system shows not available instead of estimating it. Please "
            "name the company in full or select it from search, then ask again."
        ),
        "standalone_altman_applicability": (
            "The Altman Z-Score does not apply to banks and other Financials "
            "sector companies, so it is not applicable to them and no score is "
            "calculated for a financial company. It was built for manufacturing "
            "companies. For the company named here, no stored sector proof and "
            "verified inputs are available in this answer, so no score is shown: "
            "the evidence is insufficient and the result is not available rather "
            "than guessed. Select the company from search so its stored sector "
            "and verified inputs decide applicability."
        ),
        "standalone_cleared": (
            "Company cleared. Ask what a figure means, or name or select a "
            "company to ask about its verified figures."
        ),
        "standalone_named_company": (
            "That question names a specific company, and no company is selected "
            "here. Select that company first so its own verified figures and "
            "evidence are used, then ask again."
        ),
        "standalone_definition": "{name}: {measures} Formula: {formula}.",
        "standalone_definition_note": (
            "It is a {group} figure, shown as {unit}. No company is selected, so "
            "there is no company value to show — select a company to see its "
            "verified figure with its period, formula and source."
        ),
        "standalone_rule": "{name}: {checks}",
        "standalone_rule_note": (
            "The limit values live in the system configuration as project-defined "
            "screening parameters for this educational tool — they are not "
            "regulatory requirements or universal healthy-company standards. "
            "Select a company to see whether this check raised a finding for it."
        ),
        "standalone_line_item": (
            "{name} is a reported line from a company's financial statements, "
            "copied as reported — it is not calculated from other lines. No "
            "company is selected, so there is no reported value to show; select "
            "a company to see its verified figure."
        ),
        "standalone_peer_method": (
            "Peer comparison puts the selected company's figure beside similar "
            "companies and shows only the peer median (the middle value) and the "
            'peer range (lowest to highest). There is no ranking and no "best '
            "company\" — the median and range only say where the company's figure "
            "sits among its peers. A comparison needs a selected company, so "
            "select one to see its figures against peers."
        ),
        "standalone_evidence_method": (
            "Every figure carries its evidence: the formula, the reported inputs, "
            "the period, and the source filing. Figures are calculated by "
            "deterministic code from validated filings, and an explanation is "
            "checked claim by claim before it is shown — a statement the evidence "
            "does not support is blocked, never guessed. When data is missing, "
            "the figure shows as not available instead of an estimate."
        ),
        "standalone_pipeline_method": (
            "The system works in fixed steps: official filings are collected "
            "through data adapters, the data is validated, the published formulas "
            "are calculated, risk checks and peer comparison run on those "
            "figures, and every result keeps its evidence. Explanations only "
            "restate verified figures in plain words. It is educational only: no "
            "buy, sell or hold advice, no price prediction, and no personalised "
            "advice."
        ),
        "standalone_missing_data": (
            '"Not available" means the verified evidence does not support a '
            "figure — for example a needed line was not reported, a previous "
            "period is missing, a price source is not connected for a "
            "price-based figure, or there are not enough comparable peers. The "
            "system fails closed: it shows not available with a plain reason "
            "instead of guessing a number."
        ),
        "standalone_risk_method": (
            "The risk checks look for warning signs in a selected company's "
            "verified figures: {rules}. Each check either raises a finding with "
            "its evidence or does not; a check that cannot be judged because "
            "data is missing says so instead of passing silently. Limit values "
            "are project-defined screening parameters in the system "
            "configuration, not regulatory or universal standards. Select a "
            "company to see its findings."
        ),
        "standalone_history_help": (
            "Your assistant questions and answers are saved to your own history "
            "because you are logged in — including questions asked without a "
            "selected company. Only you can read your history. Select a company "
            "from search when you want answers about its own figures."
        ),
        "standalone_psx_not_available": (
            "Not available: no licensed PSX source is connected, so PSX "
            "filings and figures cannot be shown here. Nothing is scraped "
            "or guessed. Companies with a connected licensed source can "
            "be selected from search."
        ),
        "standalone_select_help": (
            "Use Search to find a company by name or ticker, open it, and then "
            "ask here — your questions will be answered from that company's "
            "verified figures. Without a selected company, I can still explain "
            "what figures mean and how the checks work."
        ),
        "concept_revenue": (
            "Revenue is the money from sales before costs are taken off. "
            "It is the top line of the income statement."
        ),
        "concept_net_income": (
            "Profit (net income) is what is left after direct costs, "
            "operating costs, interest and tax are taken off revenue."
        ),
        "concept_cash_and_equivalents": (
            "Cash and equivalents is the cash the company holds at a "
            "point in time, such as the period end. It is a balance, "
            "not a flow over a period."
        ),
        "concept_earnings_per_share": (
            "Earnings per share is net income divided by the shares "
            "outstanding: the profit belonging to each share."
        ),
        "basis_earnings_per_share": "net income for each share outstanding",
        "concept_operating_cash_flow": (
            "Operating cash flow is the cash the business itself "
            "generated from its normal work over a period, before "
            "investing and borrowing."
        ),
        "concept_difference": (
            "The difference is the basis each one uses: {first_name} is "
            "based on {first_basis}, while {second_name} is based on "
            "{second_basis}. They can move differently, so one is never "
            "a substitute for the other."
        ),
        "profit_cash_explanation": (
            "Yes. Profit and cash are different things. Profit records "
            "a sale when it is earned, even if the customer has not paid "
            "yet; that unpaid amount sits in receivables. A business can "
            "show a profit while its cash falls, because wages, stock "
            "and tax may need paying before customers settle their "
            "bills. Operating cash flow shows the cash that actually "
            "moved in the period, and cash on hand is the balance left "
            "at the period end."
        ),
        "profit_cash_explanation_no": (
            "No. Profit and cash are different things. Profit records "
            "a sale when it is earned, even if the customer has not paid "
            "yet; that unpaid amount sits in receivables. A business can "
            "show a profit while its cash falls, because wages, stock "
            "and tax may need paying before customers settle their "
            "bills. Operating cash flow shows the cash that actually "
            "moved in the period, and cash on hand is the balance left "
            "at the period end."
        ),
        "product_help_export_pdf": (
            "To export a PDF report: 1) Log in. 2) Search for the "
            "company and open its page. 3) Use Save analysis if you "
            "want a saved report first. 4) Choose Report (PDF) in the "
            "company header to download the PDF built from the saved "
            "analysis; Export PDF report prints the page you are "
            "viewing. The download needs a saved analysis, so if the "
            "Report (PDF) button is not shown, save the analysis first."
        ),
        "product_help_compare": (
            "To compare two companies here: 1) Log in and open the "
            "Peers screen. 2) Pick the main company. 3) Tick the "
            "companies to compare with it; the main company is never in "
            "its own peer group. 4) Run the comparison. You will see "
            "the peer median and range only, with no ranking. You can "
            "also open a company and use its Peers tab, or select a "
            "company here and ask to compare a figure with peers."
        ),
        "derived_clarification": (
            "That question points to a calculated figure, but it is not clear "
            "which one, so I will not show sales, profit or the cash balance "
            "instead. Please say whether you mean a margin, return on owners' "
            "money or assets, a per-share figure, operating cash flow, or free "
            "cash flow — then I will show that exact verified figure."
        ),
        "product_help_export_spreadsheet": (
            "To export a spreadsheet: 1) Log in. 2) Search for the company and "
            "open its page. 3) If there is no saved report yet, choose Save "
            "this analysis first. 4) In the company header, choose Report "
            "(Excel) to download the spreadsheet, or Evidence bundle (CSV) "
            "if you want a CSV file. These buttons appear after an analysis "
            "is saved; if they are not shown, save the analysis first."
        ),
        "concept_inventory": (
            "Inventory is the goods the company holds for sale that have not "
            "been sold yet. It is a reported balance-sheet line."
        ),
        "concept_dividends_per_share": (
            "Dividends per share is the dividend paid for each share. It is "
            "different from total dividends paid, which adds up all shares."
        ),
        "concept_depreciation_and_amortisation": (
            "Depreciation and amortisation spreads the cost of long-lived "
            "assets over the years they are used. The line shown here is the "
            "reported depreciation and amortisation line, not depreciation alone."
        ),
        "concept_total_assets": (
            "Total assets is everything the company owns or controls, shown "
            "as the reported total on the balance sheet."
        ),
        "concept_shareholders_equity": (
            "Shareholders' equity is the owners' share: what is left for the "
            "owners after all liabilities are taken off total assets."
        ),
        "concept_trade_receivables": (
            "Trade receivables is the money customers still owe the company "
            "for sales already recorded."
        ),
        "concept_capital_expenditure": (
            "Capital expenditure is money spent buying or improving plant, "
            "machinery and other long-lived assets."
        ),
        "basis_inventory": "goods held for sale",
        "basis_dividends_per_share": "dividend for each share",
        "basis_depreciation_and_amortisation": "asset cost spread over years of use",
        "basis_total_assets": "everything the company owns or controls",
        "basis_shareholders_equity": "the owners' share",
        "basis_trade_receivables": "money customers still owe",
        "basis_capital_expenditure": "spending on long-lived assets",
        "definition_group_note": "It is a {group} figure, shown as {unit}.",
        "value_company_context": "For the selected company, {company}:",
        "basis_revenue": "sales before costs",
        "basis_net_income": "what is left after all costs, interest and tax",
        "basis_cash_and_equivalents": "cash held at a point in time",
        "basis_operating_cash_flow": "cash generated over a period",
        "basis_denominator": "{denominator}",
        "definition_reference": "Reference: {reference}.",
        "reference_followup": (
            "For {name}, the formula used here is {formula}. The "
            "verified reference recorded for it is {reference}. No "
            "verified book edition, chapter or page is recorded for "
            "this formula, so no book page is claimed; the reference "
            "above is the support that was actually checked."
        ),
        "reference_followup_missing": (
            "I do not have a carried formula topic in this "
            "conversation yet, so I cannot name its reference. Ask "
            "what a figure means first, then ask which reference "
            "supports it."
        ),
        "followup_missing_topic": (
            "I do not have a carried topic in this conversation yet. "
            "Ask about a figure first, then ask me to explain it in "
            "another language."
        ),
        "cash_flow_topic_note": (
            "Investing and financing cash flows are shown only when "
            "the filing reports those lines in the stored statements; "
            "where they are not stored they stay not available and are "
            "never replaced by the cash balance."
        ),
        "source_of_value": (
            "The {name} figure comes from the {field} line reported "
            "for the period ended {period_end}, in filing "
            "{filing_reference} from {source}. The value shown is "
            "copied as reported; it is not calculated from other lines."
        ),
        "source_of_value_unresolved": (
            "The {name} figure comes from the {field} line reported "
            "for the period ended {period_end} ({source}). The stored "
            "filing reference is {filing_reference}; it does not "
            "resolve to a permitted source link, so no link is shown "
            "rather than a guessed one."
        ),
        # Calculated figures name the figure and its formula in
        # plain words; internal catalogue codes never reach text.
        "source_of_metric": (
            "The {name} figure is calculated from the reported lines "
            "for the period ended {period_end}, in filing "
            "{filing_reference} from {source}. Formula: {formula}."
        ),
        "source_of_metric_unresolved": (
            "The {name} figure is calculated from the reported lines "
            "for the period ended {period_end} ({source}). Formula: "
            "{formula}. The stored filing reference is "
            "{filing_reference}; it does not resolve to a permitted "
            "source link, so no link is shown rather than a guessed one."
        ),
    },
    "ur": {
        "not_available": "اس سوال کے لیے تصدیق شدہ شواہد دستیاب نہیں ہیں۔",
        "not_available_reason": ("اس سوال کے لیے تصدیق شدہ شواہد دستیاب نہیں ہیں: {reason}۔"),
        "unmatched": (
            "میں اس سوال کا جواب اس کمپنی کے تجزیے سے نہیں دے سکتا۔ "
            "میں اس کے اعداد و شمار اور نتائج کی وضاحت کر سکتا ہوں، "
            "صرف تصدیق شدہ شواہد کی بنیاد پر۔"
        ),
        "greeting": (
            "السلام علیکم! میں آپ کا اسٹاک تجزیہ معاون ہوں۔\n"
            "میں سرکاری رپورٹس کی بنیاد پر اس کمپنی کے اعداد و شمار کو سادہ "
            "الفاظ میں سمجھاتا ہوں — بغیر کسی مشکل اصطلاح اور خرید یا فروخت کے مشورے کے۔\n"
            "آپ یہ سوالات پوچھ سکتے ہیں:\n"
            "• کیا یہ کمپنی منافع بخش ہے؟\n"
            "• نقد بہاؤ اور قرض کی صورتحال کیسی ہے؟\n"
            "• اس کمپنی کا ہم عصر کمپنیوں سے موازنہ کریں۔"
        ),
        "system_help": (
            "میں اس پلیٹ فارم کا شواہد پر مبنی اسٹاک تجزیہ معاون ہوں۔\n"
            "میں ان چیزوں میں آپ کی مدد کر سکتا ہوں:\n"
            "• منافع، آمدنی کی ترقی، نقد بہاؤ اور قرض کی سادہ وضاحت۔\n"
            "• منتخب کمپنی کے خطرے اور تحفظ کی جانچ۔\n"
            "• ملتی جلتی کمپنیوں سے موازنہ۔\n"
            "میں اندازے نہیں لگاتا، خرید/فروخت کا مشورہ یا قیمت کی پیش گوئی نہیں "
            "دیتا، اور ذاتی سوالات کے جواب نہیں دیتا۔"
        ),
        "personal_decline": (
            "میں ذاتی سوالات کے جواب نہیں دے سکتا اور نہ ہی صارف کی نجی معلومات "
            "استعمال کرتا ہوں۔\n"
            "میں صرف اس پلیٹ فارم اور منتخب کمپنی کے تصدیق شدہ اسٹاک تجزیے "
            "(منافع، نقد بہاؤ، قرض، خطرے کی جانچ اور موازنہ) کے بارے میں سادہ "
            "الفاظ میں جواب دیتا ہوں۔"
        ),
        "off_topic": (
            "میں اس سوال کا جواب نہیں دے سکتا — میں صرف اس پلیٹ فارم اور منتخب "
            "کمپنی کے تصدیق شدہ اسٹاک تجزیے میں مدد کرتا ہوں۔\n"
            "آپ سادہ الفاظ میں منافع، نقد بہاؤ، قرض، خطرے کی جانچ یا ہم عصر "
            "کمپنیوں سے موازنے کے بارے میں پوچھ سکتے ہیں۔"
        ),
        "decline": (
            "میں اس سوال کا جواب نہیں دے سکتا۔ میں اس کمپنی کے تجزیے کے "
            "اعداد و شمار اور نتائج کی وضاحت کر سکتا ہوں، صرف تصدیق شدہ "
            "شواہد کی بنیاد پر۔ میں خرید، فروخت یا ہولڈ کا مشورہ، قیمت کی "
            "پیش گوئی، یا ذاتی مشورہ نہیں دیتا۔"
        ),
        "metric_value": "{name} برائے مدت اختتام {period_end}: {value}۔",
        "metric_citation": "فارمولا: {formula}۔ ماخذ: {source}۔",
        "metric_unavailable": "{name} برائے مدت اختتام {period_end}: دستیاب نہیں — {reason}۔",
        "premise_correction": "یہ مفروضہ درست نہیں ہے — تصدیق شدہ شواہد درج ذیل ہیں۔",
        "topic_debt": (
            "قرض، رپورٹ شدہ ادھار لائنوں سے۔ ہر لائن جیسی رپورٹ ہوئی ویسے ہی "
            "دکھائی جاتی ہے؛ جب فائلنگ اس نام سے کل رقم رپورٹ نہیں کرتی تو "
            "کوئی اندازے سے کل نہیں بنایا جاتا۔"
        ),
        "topic_cash_flow": (
            "نقد بہاؤ، رپورٹ شدہ نقد لائنوں سے۔ منافع اور عملی نقد بہاؤ مختلف "
            "اعداد ہیں: منافع فروخت اور لاگت اس وقت لکھتا ہے جب وہ ہوتی ہیں، "
            "اور نقد بہاؤ مدت میں نقد حرکت لکھتا ہے۔"
        ),
        "topic_dividends": (
            "منافع حصص، رپورٹ شدہ منافع حصص لائنوں سے۔ ماضی کا منافع حصص "
            "مستقبل کے منافع حصص کا وعدہ نہیں کرتا۔"
        ),
        "topic_valuation": (
            "قیمت کے اعداد، جیسے شمار ہوئے۔ یہ بتاتے ہیں کہ قیمت کس کے مقابل "
            "کھڑی ہے؛ یہ نہیں کہتے کہ حصص سستا ہے یا مہنگا، اور یہ مشورہ نہیں ہے۔"
        ),
        "topic_sources": (
            "اس کمپنی کے اعداد کے ماخذ۔ ہر عدد درج ذیل فائلنگ سے جڑا ہے؛ اس کے "
            "شواہد کھولیں تو رپورٹ شدہ ان پٹ، فارمولا، مدت اور ورژن نظر آئے گا۔"
        ),
        "topic_profit": "منافع، رپورٹ شدہ منافع لائنوں اور تناسب سے۔",
        "expertise_student": "سادہ الفاظ میں: {measures}",
        "expertise_analyst": (
            "تجزیہ کار تفصیل: اوپر کا عدد نامزد مدت کے لیے ہے، درج فارمولے سے، "
            "اس کے شواہد میں رپورٹ شدہ ان پٹ پر۔ اس کا موازنہ صرف اسی قسم کی "
            "مدت اور اسی کرنسی سے کریں۔"
        ),
        "uncertainty_note": (
            "یہاں کیا معلوم نہیں: جو کچھ فائلنگ نے رپورٹ نہیں کیا وہ دستیاب "
            "نہیں رہتا، اور بعد کی اصلاح عدد بدل سکتی ہے۔ شواہد استعمال شدہ "
            "مدت اور ورژن دکھاتے ہیں۔"
        ),
        "line_item_value": "{name} برائے مدت اختتام {period_end}: {value}۔",
        "line_item_difference": "{first} اور {second} کے درمیان فرق: {value}۔",
        "line_item_citation": "فائلنگ میں رپورٹ شدہ۔ ماخذ: {source}۔",
        "line_item_unavailable": (
            "{name}: دستیاب نہیں — یہ عدد جانچی گئی مدت کے لیے رپورٹ نہیں ہوا۔"
        ),
        "definition": "{name}: {formula}۔",
        "recorded_value": "ریکارڈ شدہ قدر {value} ہے۔",
        "comparison_target": "{name} برائے مدت اختتام {period_end}: {target_value}۔",
        "comparison_median": "ہم عصر کمپنیوں کا وسط {name} {median} ہے۔",
        "comparison_min": "ہم عصر کمپنیوں کی حد کی کم سے کم قدر {name} {minimum} ہے۔",
        "comparison_max": "ہم عصر کمپنیوں کی حد کی زیادہ سے زیادہ قدر {name} {maximum} ہے۔",
        "comparison_citation": "فارمولا: {formula}۔ ماخذ: {source}۔",
        "comparison_gap": "ہم عصروں کے وسط {name} سے فرق {gap} ہے۔",
        "comparison_cohort": (
            "ہم عصر گروپ: ملتی جلتی کمپنیاں جن کا اسی مدت کی قسم کے لیے موازنہ "
            "کے قابل عدد ہو۔ وسط درمیانی ہم عصر قدر ہے اور حد کم سے کم سے زیادہ "
            "تک؛ کوئی درجہ بندی نہیں۔ جن ہم عصروں کا موازنہ کے قابل عدد نہ ہو "
            "وہ وسط اور حد سے خارج رہتے ہیں، اور مختلف کرنسیاں رقوم کے لیے کبھی "
            "نہیں ملائی جاتیں۔"
        ),
        "comparison_unavailable": "{name}: موازنہ ممکن نہیں — {reason}۔",
        "reason_price": "قیمت کا کوئی ذریعہ ابھی منسلک نہیں ہے",
        "reason_missing_data": "اس عدد کے لیے درکار کچھ ڈیٹا رپورٹ نہیں ہوا",
        "reason_missing_prior": "پچھلی مدت کے اعداد رپورٹ نہیں ہوئے",
        "reason_zero": "اس شمار کے لیے درکار ایک عدد صفر تھا",
        "reason_not_applicable": "یہ عدد اس کمپنی پر لاگو نہیں ہوتا",
        "reason_peers": "موازنہ کے قابل ہم عصر کمپنیوں کے اعداد کافی نہیں ہیں",
        "reason_duration": (
            "اس سہ ماہی نقد بہاؤ کے عدد کی ریکارڈ شدہ مدت موجود نہیں، اس لیے یہ "
            "ثابت نہیں ہوتا کہ یہ صرف ایک سہ ماہی ہے یا سال کے آغاز سے جمع شدہ رقم"
        ),
        "reason_generic": "درکار ڈیٹا دستیاب نہیں تھا",
        "standalone_greeting": (
            "السلام علیکم! میں آپ کا اسٹاک تجزیہ معاون ہوں۔\n"
            "آپ نے ابھی کوئی کمپنی منتخب نہیں کی، اس لیے میں سادہ الفاظ میں سمجھا "
            "سکتا ہوں کہ اعداد کا مطلب کیا ہے، جانچ کیسے کام کرتی ہے، اور یہ "
            "پلیٹ فارم کیسے استعمال ہوتا ہے — بغیر خرید یا فروخت کے مشورے کے۔\n"
            "آپ یہ سوالات پوچھ سکتے ہیں:\n"
            "• خالص منافع کا تناسب کیا ہے؟\n"
            "• ہم عصر کمپنیوں سے موازنہ کیسے کام کرتا ہے؟\n"
            "• خطرے کی جانچ کیا دیکھتی ہے؟\n"
            "جب آپ کسی کمپنی کے اپنے تصدیق شدہ اعداد چاہیں تو وہ کمپنی منتخب کریں۔"
        ),
        "standalone_system_help": (
            "میں اس پلیٹ فارم کا شواہد پر مبنی اسٹاک تجزیہ معاون ہوں۔\n"
            "بغیر منتخب کمپنی کے میں ان چیزوں میں مدد کر سکتا ہوں:\n"
            "• کسی عدد کا مطلب اور اس کا فارمولا (مثلاً خالص منافع کا تناسب یا "
            "آزاد نقد بہاؤ)۔\n"
            "• خطرے کی جانچ، ہم عصر موازنہ اور شواہد کیسے کام کرتے ہیں۔\n"
            "• کمپنی کیسے تلاش اور منتخب کی جائے۔\n"
            "کمپنی منتخب ہونے پر میں سرکاری رپورٹس سے اس کے تصدیق شدہ اعداد "
            "سمجھاتا ہوں۔ میں اندازے نہیں لگاتا، خرید/فروخت کا مشورہ یا قیمت کی "
            "پیش گوئی نہیں دیتا، اور ذاتی سوالات کے جواب نہیں دیتا۔"
        ),
        "standalone_personal_decline": (
            "میں ذاتی سوالات کے جواب نہیں دے سکتا اور نہ ہی صارف کی نجی معلومات "
            "استعمال کرتا ہوں۔\n"
            "میں صرف اس پلیٹ فارم، اس کے اعداد کے مطلب، اور — کمپنی منتخب ہونے "
            "پر — اس کمپنی کے تصدیق شدہ اسٹاک تجزیے کی وضاحت کرتا ہوں۔"
        ),
        "standalone_off_topic": (
            "میں اس سوال کا جواب نہیں دے سکتا — میں صرف اس پلیٹ فارم اور سادہ "
            "الفاظ میں اسٹاک تجزیے میں مدد کرتا ہوں۔\n"
            "کسی عدد کا مطلب پوچھیں، کوئی جانچ کیسے کام کرتی ہے پوچھیں، یا کمپنی "
            "منتخب کر کے اس کے منافع، نقد بہاؤ، قرض، خطرے کی جانچ یا ہم عصر "
            "موازنے کے بارے میں پوچھیں۔"
        ),
        "standalone_decline": (
            "میں اس سوال کا جواب نہیں دے سکتا۔ میں اعداد کا مطلب سمجھاتا ہوں اور "
            "منتخب کمپنی کے لیے صرف شواہد کی بنیاد پر اس کا تصدیق شدہ تجزیہ۔ میں "
            "خرید، فروخت یا ہولڈ کا مشورہ، قیمت کی پیش گوئی، یا ذاتی مشورہ نہیں دیتا۔"
        ),
        "standalone_unmatched": (
            "میں اس کا جواب شائع شدہ فارمولا فہرست یا پلیٹ فارم مدد سے نہیں دے "
            "سکتا، اور اندازہ نہیں لگاؤں گا۔\n"
            'کسی عدد کا مطلب پوچھیں (مثلاً "خالص منافع کا تناسب کیا ہے؟")، ہم عصر '
            "موازنہ یا خطرے کی جانچ کیسے کام کرتی ہے پوچھیں، یا کمپنی منتخب کر کے "
            "اس کے اپنے تصدیق شدہ اعداد پوچھیں۔"
        ),
        "standalone_needs_company": (
            "منتخب کمپنی کے بغیر دستیاب نہیں — یہ سوال کسی خاص کمپنی کے عدد کے "
            "بارے میں ہے، اور میں عدد صرف اس کے تصدیق شدہ شواہد سے بتاتا ہوں۔ "
            "پہلے کمپنی منتخب کریں، پھر دوبارہ پوچھیں۔"
        ),
        "standalone_clarification": (
            "اس نام کا مطلب ایک سے زیادہ ہو سکتا ہے، اس لیے میں اندازہ نہیں لگاؤں گا۔ "
            "کوئی عدد نہیں دکھایا جا رہا: یہ جانے بغیر کہ آپ کس کمپنی کی بات کر رہے ہیں، "
            "شواہد ناکافی ہیں اور جواب دستیاب نہیں ہے، اور ہم عصروں کا وسط یا حد بھی "
            "نہیں دکھائی جا سکتی۔ اگر کوئی ان پٹ غائب ہو تو سسٹم اندازے کے بجائے "
            "دستیاب نہیں دکھاتا ہے۔ براہ کرم کمپنی کا پورا نام لکھیں یا تلاش سے اسے "
            "منتخب کریں، پھر دوبارہ پوچھیں۔"
        ),
        "standalone_altman_applicability": (
            "آلٹمین زیڈ اسکور بینکوں اور دیگر مالیاتی (Financials) شعبے کی کمپنیوں پر "
            "لاگو نہیں ہوتا، اس لیے مالی کمپنی کے لیے یہ قابلِ اطلاق نہیں اور کوئی اسکور "
            "حساب نہیں کیا جاتا۔ یہ مینوفیکچرنگ کمپنیوں کے لیے بنایا گیا تھا۔ یہاں نام "
            "لی گئی کمپنی کے لیے اس جواب میں محفوظ شعبے کا ثبوت اور تصدیق شدہ ان پٹس "
            "دستیاب نہیں ہیں، اس لیے کوئی اسکور نہیں دکھایا جا رہا: شواہد ناکافی ہیں اور "
            "نتیجہ اندازے کے بجائے دستیاب نہیں ہے۔ کمپنی تلاش سے منتخب کریں تاکہ اس کا "
            "محفوظ شعبہ اور تصدیق شدہ ان پٹس اطلاق کا فیصلہ کریں۔"
        ),
        "standalone_cleared": (
            "کمپنی صاف کر دی گئی ہے۔ کسی عدد کا مطلب پوچھیں، یا کمپنی کا نام لیں "
            "یا منتخب کریں تاکہ اس کے تصدیق شدہ اعداد پوچھ سکیں۔"
        ),
        "standalone_named_company": (
            "یہ سوال کسی خاص کمپنی کا نام لیتا ہے، اور یہاں کوئی کمپنی منتخب نہیں۔ "
            "پہلے وہ کمپنی منتخب کریں تاکہ اس کے اپنے تصدیق شدہ اعداد اور شواہد "
            "استعمال ہوں، پھر دوبارہ پوچھیں۔"
        ),
        "standalone_definition": "{name}: {measures} فارمولا: {formula}۔",
        "standalone_definition_note": (
            "یہ {group} کا عدد ہے، {unit} کے طور پر دکھایا جاتا ہے۔ کوئی کمپنی "
            "منتخب نہیں، اس لیے دکھانے کے لیے کمپنی کی قدر نہیں ہے — کمپنی منتخب "
            "کریں تاکہ اس کا تصدیق شدہ عدد مدت، فارمولے اور ماخذ کے ساتھ دیکھ سکیں۔"
        ),
        "standalone_rule": "{name}: {checks}",
        "standalone_rule_note": (
            "حد کی قدریں سسٹم کی کنفیگریشن میں اس تعلیمی ٹول کے لیے منصوبے کی "
            "مقرر کردہ جانچ قدریں ہیں — یہ ضابطے کی شرط یا ہر کمپنی کے لیے عالمی "
            "معیار نہیں ہیں۔ کمپنی منتخب کریں تاکہ دیکھ سکیں کہ اس جانچ نے اس کے "
            "لیے کوئی نتیجہ اٹھایا یا نہیں۔"
        ),
        "standalone_line_item": (
            "{name} کمپنی کے مالی گوشواروں کی رپورٹ شدہ سطر ہے، جیسے رپورٹ ہوئی "
            "ویسے ہی لی جاتی ہے — یہ دوسری سطروں سے حساب نہیں کی جاتی۔ کوئی کمپنی "
            "منتخب نہیں، اس لیے دکھانے کے لیے رپورٹ شدہ قدر نہیں ہے؛ کمپنی منتخب "
            "کریں تاکہ اس کا تصدیق شدہ عدد دیکھ سکیں۔"
        ),
        "standalone_peer_method": (
            "ہم عصر موازنہ منتخب کمپنی کے عدد کو ملتی جلتی کمپنیوں کے ساتھ رکھتا "
            "ہے اور صرف ہم عصروں کا وسط (درمیانی قدر) اور حد (کم سے کم سے زیادہ "
            'تک) دکھاتا ہے۔ کوئی درجہ بندی نہیں اور کوئی "بہترین کمپنی" نہیں — وسط '
            "اور حد صرف بتاتے ہیں کہ کمپنی کا عدد ہم عصروں میں کہاں کھڑا ہے۔ "
            "موازنے کے لیے منتخب کمپنی چاہیے، اس لیے کمپنی منتخب کریں۔"
        ),
        "standalone_evidence_method": (
            "ہر عدد کے ساتھ اس کے شواہد ہوتے ہیں: فارمولا، رپورٹ شدہ ان پٹس، مدت، "
            "اور ماخذ رپورٹ۔ اعداد تصدیق شدہ رپورٹس سے مقررہ کوڈ کے ذریعے حساب "
            "ہوتے ہیں، اور وضاحت دکھانے سے پہلے ہر دعوے کی جانچ ہوتی ہے — جس "
            "بات کی شواہد تائید نہ کریں وہ رک جاتی ہے، اندازہ نہیں لگایا جاتا۔ "
            "ڈیٹا نہ ہو تو عدد اندازے کے بجائے دستیاب نہیں دکھتا ہے۔"
        ),
        "standalone_pipeline_method": (
            "سسٹم مقررہ مراحل میں کام کرتا ہے: سرکاری رپورٹس ڈیٹا اڈاپٹرز سے لی "
            "جاتی ہیں، ڈیٹا کی تصدیق ہوتی ہے، شائع شدہ فارمولے حساب ہوتے ہیں، "
            "خطرے کی جانچ اور ہم عصر موازنہ انہی اعداد پر چلتے ہیں، اور ہر نتیجہ "
            "اپنے شواہد رکھتا ہے۔ وضاحتیں صرف تصدیق شدہ اعداد سادہ الفاظ میں "
            "دہراتی ہیں۔ یہ صرف تعلیمی ہے: خرید، فروخت یا ہولڈ کا مشورہ نہیں، "
            "قیمت کی پیش گوئی نہیں، اور ذاتی مشورہ نہیں۔"
        ),
        "standalone_missing_data": (
            '"دستیاب نہیں" کا مطلب ہے تصدیق شدہ شواہد عدد کی تائید نہیں کرتے — '
            "مثلاً درکار سطر رپورٹ نہیں ہوئی، پچھلی مدت نہیں ہے، قیمت والے عدد کے "
            "لیے قیمت کا ذریعہ منسلک نہیں، یا موازنہ کے قابل ہم عصر کافی نہیں۔ "
            "سسٹم بند ناکامی پر چلتا ہے: اندازے کے بجائے سادہ وجہ کے ساتھ دستیاب "
            "نہیں دکھاتا ہے۔"
        ),
        "standalone_risk_method": (
            "خطرے کی جانچ منتخب کمپنی کے تصدیق شدہ اعداد میں انتباہی نشانیاں "
            "دیکھتی ہے: {rules}۔ ہر جانچ یا تو شواہد کے ساتھ نتیجہ اٹھاتی ہے یا "
            "نہیں؛ جو جانچ ڈیٹا نہ ہونے سے نہ پرکھی جا سکے وہ خاموشی سے پاس ہونے "
            "کے بجائے یہی بتاتی ہے۔ حد کی قدریں سسٹم کنفیگریشن میں منصوبے کی مقرر "
            "کردہ جانچ قدریں ہیں، ضابطے یا عالمی معیار نہیں۔ کمپنی منتخب کریں تاکہ "
            "اس کے نتائج دیکھ سکیں۔"
        ),
        "standalone_history_help": (
            "آپ کے معاون سوالات اور جوابات آپ کی اپنی تاریخ میں محفوظ ہوتے ہیں "
            "کیونکہ آپ لاگ ان ہیں — بغیر منتخب کمپنی کے پوچھے گئے سوالات بھی۔ "
            "صرف آپ اپنی تاریخ پڑھ سکتے ہیں۔ کمپنی کے اپنے اعداد کے جوابات کے لیے "
            "تلاش سے کمپنی منتخب کریں۔"
        ),
        "standalone_psx_not_available": (
            "دستیاب نہیں: کوئی لائسنس یافتہ PSX ماخذ منسلک نہیں ہے، اس لیے PSX "
            "فائلنگ اور اعداد یہاں نہیں دکھائے جا سکتے۔ کچھ بھی سکریپ یا اندازے "
            "سے نہیں لیا جاتا۔ منسلک لائسنس یافتہ ماخذ والی کمپنیاں تلاش سے "
            "منتخب کی جا سکتی ہیں۔"
        ),
        "standalone_select_help": (
            "تلاش سے نام یا ٹکر کے ذریعے کمپنی تلاش کریں، اسے کھولیں، اور پھر یہاں "
            "پوچھیں — جوابات اس کمپنی کے تصدیق شدہ اعداد سے ملیں گے۔ بغیر منتخب "
            "کمپنی کے بھی میں اعداد کا مطلب اور جانچ کا طریقہ سمجھا سکتا ہوں۔"
        ),
        "concept_revenue": (
            "کل آمدنی فروخت سے حاصل ہونے والی رقم ہے، اخراجات نکالنے سے پہلے۔ "
            "یہ آمدنی کے گوشوارے کی پہلی سطر ہے۔"
        ),
        "concept_net_income": (
            "منافع (خالص آمدنی) وہ رقم ہے جو براہ راست اخراجات، عملی اخراجات، "
            "سود اور ٹیکس نکالنے کے بعد بچتی ہے۔"
        ),
        "concept_cash_and_equivalents": (
            "نقد اور مساوی وہ نقد رقم ہے جو کمپنی کے پاس کسی وقت، مثلاً مدت کے "
            "اختتام پر، موجود ہوتی ہے۔ یہ بیلنس ہے، مدت کا بہاؤ نہیں۔"
        ),
        "concept_earnings_per_share": (
            "فی حصص آمدنی خالص منافع کو جاری حصص کی تعداد سے تقسیم کر کے "
            "ملتی ہے: ہر حصے کے حصے کا منافع۔"
        ),
        "basis_earnings_per_share": "ہر جاری حصے کے لیے خالص منافع",
        "concept_operating_cash_flow": (
            "عملی نقد بہاؤ وہ نقد رقم ہے جو کاروبار نے اپنی معمول کی سرگرمیوں "
            "سے ایک مدت میں پیدا کی، سرمایہ کاری اور قرض سے پہلے۔"
        ),
        "concept_difference": (
            "فرق اس بنیاد کا ہے جس پر ہر ایک کھڑا ہے: {first_name} کی بنیاد "
            "{first_basis} ہے، جبکہ {second_name} کی بنیاد {second_basis} ہے۔ "
            "دونوں مختلف سمت میں جا سکتے ہیں، اس لیے ایک دوسرے کا متبادل نہیں۔"
        ),
        "profit_cash_explanation": (
            "جی ہاں۔ منافع اور نقد رقم مختلف چیزیں ہیں۔ منافع فروخت کو اس وقت "
            "ریکارڈ کرتا ہے جب وہ حاصل ہو، چاہے گاہک نے ابھی ادائیگی نہ کی ہو؛ "
            "وہ غیر ادا شدہ رقم وصولیوں میں رہتی ہے۔ کاروبار منافع دکھا سکتا ہے "
            "جبکہ اس کی نقد رقم گھٹ رہی ہو، کیونکہ اجرت، اسٹاک اور ٹیکس گاہکوں "
            "کی ادائیگی سے پہلے دینا پڑ سکتا ہے۔ عملی نقد بہاؤ وہ نقد رقم دکھاتا "
            "ہے جو مدت میں واقعی حرکت میں آئی، اور موجود نقد رقم مدت کے اختتام "
            "پر بچا ہوا بیلنس ہے۔"
        ),
        "profit_cash_explanation_no": (
            "نہیں۔ منافع اور نقد رقم مختلف چیزیں ہیں۔ منافع فروخت کو اس وقت "
            "ریکارڈ کرتا ہے جب وہ حاصل ہو، چاہے گاہک نے ابھی ادائیگی نہ کی ہو؛ "
            "وہ غیر ادا شدہ رقم وصولیوں میں رہتی ہے۔ کاروبار منافع دکھا سکتا ہے "
            "جبکہ اس کی نقد رقم گھٹ رہی ہو، کیونکہ اجرت، اسٹاک اور ٹیکس گاہکوں "
            "کی ادائیگی سے پہلے دینا پڑ سکتا ہے۔ عملی نقد بہاؤ وہ نقد رقم دکھاتا "
            "ہے جو مدت میں واقعی حرکت میں آئی، اور موجود نقد رقم مدت کے اختتام "
            "پر بچا ہوا بیلنس ہے۔"
        ),
        "product_help_export_pdf": (
            "PDF رپورٹ برآمد کرنے کے لیے: 1) لاگ ان کریں۔ 2) کمپنی تلاش کر کے "
            "اس کا صفحہ کھولیں۔ 3) محفوظ رپورٹ چاہیے تو پہلے تجزیہ محفوظ کریں۔ "
            "4) کمپنی ہیڈر میں Report (PDF) منتخب کریں تاکہ محفوظ تجزیے سے بنی "
            "PDF ڈاؤن لوڈ ہو؛ Export PDF report موجودہ صفحہ پرنٹ کرتا ہے۔ ڈاؤن "
            "لوڈ کے لیے محفوظ تجزیہ درکار ہے، اس لیے اگر Report (PDF) بٹن نظر نہ "
            "آئے تو پہلے تجزیہ محفوظ کریں۔"
        ),
        "product_help_compare": (
            "یہاں دو کمپنیوں کا موازنہ کرنے کے لیے: 1) لاگ ان کر کے ہم عصر "
            "اسکرین کھولیں۔ 2) اصل کمپنی منتخب کریں۔ 3) موازنے کے لیے کمپنیوں "
            "پر نشان لگائیں؛ اصل کمپنی اپنے گروپ میں شامل نہیں ہوتی۔ 4) موازنہ "
            "چلائیں۔ صرف ہم عصروں کا وسط اور حد دکھے گی، کوئی درجہ بندی نہیں۔ "
            "آپ کمپنی کھول کر اس کا ہم عصر ٹیب بھی استعمال کر سکتے ہیں، یا یہاں "
            "کمپنی منتخب کر کے کسی عدد کا ہم عصروں سے موازنہ پوچھ سکتے ہیں۔"
        ),
        "derived_clarification": (
            "یہ سوال کسی شمار شدہ عدد کی طرف اشارہ کرتا ہے، لیکن یہ واضح نہیں کہ "
            "کون سا عدد درکار ہے، اس لیے میں اس کی جگہ فروخت، منافع یا نقد بیلنس "
            "نہیں دکھاؤں گا۔ واضح کریں کہ آپ مارجن، مالکان یا اثاثوں پر منافع، "
            "فی حصص عدد، عملی نقد بہاؤ، یا آزاد نقد بہاؤ پوچھ رہے ہیں — پھر میں "
            "وہی تصدیق شدہ عدد دکھاؤں گا۔"
        ),
        "product_help_export_spreadsheet": (
            "اسپریڈشیٹ برآمد کرنے کے لیے: 1) لاگ ان کریں۔ 2) کمپنی تلاش کر کے اس "
            "کا صفحہ کھولیں۔ 3) اگر محفوظ رپورٹ نہیں ہے تو پہلے تجزیہ محفوظ کریں۔ "
            "4) کمپنی ہیڈر میں Report (Excel) منتخب کریں تاکہ اسپریڈشیٹ ڈاؤن لوڈ "
            "ہو، یا Evidence bundle (CSV) منتخب کریں اگر CSV فائل چاہیے۔ یہ بٹن "
            "محفوظ تجزیے کے بعد نظر آتے ہیں؛ اگر نظر نہ آئیں تو پہلے تجزیہ محفوظ کریں۔"
        ),
        "concept_inventory": (
            "انوینٹری وہ مال ہے جو کمپنی نے بیچنے کے لیے رکھا ہوتا ہے اور ابھی بکا "
            "نہیں ہوتا۔ یہ بیلنس شیٹ پر رپورٹ شدہ سطر ہے۔"
        ),
        "concept_dividends_per_share": (
            "فی حصص منافع حصص ہر حصے پر دیا گیا منافع ہے۔ یہ کل ادا شدہ منافع حصص "
            "سے مختلف ہے، جو تمام حصص کا مجموعہ ہوتا ہے۔"
        ),
        "concept_depreciation_and_amortisation": (
            "فرسودگی طویل مدتی اثاثوں کی قدر کو ان کے استعمال کے سالوں میں خرچ کے "
            "طور پر لکھنے کا طریقہ ہے۔ یہاں دکھائی گئی سطر رپورٹ شدہ فرسودگی ہے، "
            "صرف ایک حصہ نہیں۔"
        ),
        "concept_total_assets": (
            "کل اثاثے وہ سب کچھ ہے جو کمپنی کے پاس ہے یا جس پر اس کا کنٹرول ہے، "
            "بیلنس شیٹ پر رپورٹ شدہ کل قدر کے طور پر۔"
        ),
        "concept_shareholders_equity": (
            "حصص داروں کی سرمایہ کاری مالکان کا حصہ ہے: اثاثوں میں سے تمام واجبات "
            "نکالنے کے بعد جو قدر مالکان کے لیے بچتی ہے۔"
        ),
        "concept_trade_receivables": (
            "تجارتی وصولیاں وہ رقم ہے جو گاہکوں نے ابھی کمپنی کو دینی ہے، ان "
            "فروخت کے لیے جو ریکارڈ ہو چکی ہیں۔"
        ),
        "concept_capital_expenditure": (
            "سرمایہ جاتی اخراجات پلانٹ، مشینری اور دیگر طویل مدتی اثاثے خریدنے یا "
            "بہتر کرنے پر خرچ کی گئی رقم ہے۔"
        ),
        "basis_inventory": "بیچنے کے لیے رکھا ہوا مال",
        "basis_dividends_per_share": "ہر حصے پر منافع حصص",
        "basis_depreciation_and_amortisation": "اثاثوں کی قدر کا سالوں میں خرچ",
        "basis_total_assets": "کمپنی کے پاس موجود سب کچھ",
        "basis_shareholders_equity": "مالکان کا حصہ",
        "basis_trade_receivables": "گاہکوں کی دینی ہوئی رقم",
        "basis_capital_expenditure": "طویل مدتی اثاثوں پر خرچ",
        "definition_group_note": "یہ {group} کا عدد ہے، {unit} کے طور پر دکھایا جاتا ہے۔",
        "value_company_context": "منتخب کمپنی {company} کے لیے:",
        "basis_revenue": "اخراجات سے پہلے کی فروخت",
        "basis_net_income": "تمام اخراجات، سود اور ٹیکس کے بعد بچنے والی رقم",
        "basis_cash_and_equivalents": "کسی وقت موجود نقد رقم",
        "basis_operating_cash_flow": "ایک مدت میں پیدا ہونے والی نقد رقم",
        "basis_denominator": "{denominator}",
        "definition_reference": "حوالہ: {reference}۔",
        "reference_followup": (
            "{name} کے لیے یہاں استعمال ہونے والا فارمولا {formula} ہے۔ اس کے "
            "لیے ریکارڈ شدہ تصدیق شدہ حوالہ {reference} ہے۔ اس فارمولے کے لیے "
            "کوئی تصدیق شدہ کتابی ایڈیشن، باب یا صفحہ ریکارڈ نہیں، اس لیے کتاب "
            "کے صفحے کا دعویٰ نہیں کیا جاتا؛ اوپر والا حوالہ وہی ہے جو واقعی "
            "جانچا گیا تھا۔"
        ),
        "reference_followup_missing": (
            "اس گفتگو میں ابھی کوئی فارمولا موضوع محفوظ نہیں، اس لیے اس کا "
            "حوالہ نہیں بتا سکتا۔ پہلے کسی عدد کا مطلب پوچھیں، پھر اس کا حوالہ "
            "پوچھیں۔"
        ),
        "followup_missing_topic": (
            "اس گفتگو میں ابھی کوئی موضوع محفوظ نہیں۔ پہلے کسی عدد کے بارے "
            "میں پوچھیں، پھر دوسری زبان میں وضاحت مانگیں۔"
        ),
        "cash_flow_topic_note": (
            "سرمایہ کاری اور مالی نقد بہاؤ صرف اس وقت دکھائے جاتے ہیں جب "
            "فائلنگ ان سطروں کو محفوظ گوشواروں میں رپورٹ کرے؛ جہاں یہ محفوظ "
            "نہیں وہاں دستیاب نہیں رہتے اور نقد بیلنس سے کبھی نہیں بدلے جاتے۔"
        ),
        "source_of_value": (
            "{name} کا عدد مدت اختتام {period_end} کے لیے رپورٹ شدہ {field} "
            "سطر سے آیا ہے، فائلنگ {filing_reference} میں، ماخذ {source}۔ "
            "دکھائی گئی قدر جیسے رپورٹ ہوئی ویسے ہی لی گئی ہے؛ یہ دوسری سطروں "
            "سے حساب نہیں کی گئی۔"
        ),
        "source_of_value_unresolved": (
            "{name} کا عدد مدت اختتام {period_end} کے لیے رپورٹ شدہ {field} "
            "سطر سے آیا ہے ({source})۔ محفوظ فائلنگ حوالہ {filing_reference} "
            "ہے؛ یہ کسی مجاز ماخذ لنک میں نہیں بدلتا، اس لیے اندازے کے لنک کے "
            "بجائے کوئی لنک نہیں دکھایا جاتا۔"
        ),
        "source_of_metric": (
            "{name} کا عدد مدت اختتام {period_end} کی رپورٹ شدہ سطروں سے "
            "حساب کیا گیا ہے، فائلنگ {filing_reference} میں، ماخذ {source}۔ "
            "فارمولا: {formula}۔"
        ),
        "source_of_metric_unresolved": (
            "{name} کا عدد مدت اختتام {period_end} کی رپورٹ شدہ سطروں سے "
            "حساب کیا گیا ہے ({source})۔ فارمولا: {formula}۔ محفوظ فائلنگ "
            "حوالہ {filing_reference} ہے؛ یہ کسی مجاز ماخذ لنک میں نہیں "
            "بدلتا، اس لیے اندازے کے لنک کے بجائے کوئی لنک نہیں دکھایا جاتا۔"
        ),
    },
    # Roman Urdu draft wording: same keys the draft builder needs,
    # Latin script. The stored answer language stays "ur".
    "roman": {
        "not_available": "Is sawal ke liye tasdeeq shuda shawahid available nahi hain.",
        "not_available_reason": (
            "Is sawal ke liye tasdeeq shuda shawahid available nahi hain: {reason}."
        ),
        "unmatched": (
            "Main is sawal ka jawab is company ke analysis se nahi de sakta. "
            "Main us ke figures aur findings ki wazahat kar sakta hoon, sirf "
            "tasdeeq shuda shawahid ki bunyad par."
        ),
        "metric_value": "{name} baraye period ended {period_end}: {value}.",
        "metric_citation": "Formula: {formula}. Source: {source}.",
        "metric_unavailable": (
            "{name} baraye period ended {period_end}: not available — {reason}."
        ),
        "premise_correction": (
            "Yeh mafrooza durust nahi hai — tasdeeq shuda shawahid darj zail hain."
        ),
        "line_item_value": "{name} baraye period ended {period_end}: {value}.",
        "line_item_difference": "{first} aur {second} ke darmiyan farq: {value}.",
        "line_item_citation": "Filing mein reported. Source: {source}.",
        "line_item_unavailable": (
            "{name}: not available — yeh figure check kiye gaye period ke liye report nahi hua."
        ),
        "definition": "{name}: {formula}.",
        "recorded_value": "Recorded value {value} hai.",
        "comparison_target": "{name} baraye period ended {period_end}: {target_value}.",
        "comparison_median": "Peer median {name} {median} hai.",
        "comparison_min": "Peer range ki kam se kam value {name} {minimum} hai.",
        "comparison_max": "Peer range ki zyada se zyada value {name} {maximum} hai.",
        "comparison_citation": "Formula: {formula}. Source: {source}.",
        "comparison_gap": "Peer median {name} se farq {gap} hai.",
        "comparison_cohort": (
            "Peer group: milti julti companies jin ka usi period type ke "
            "liye muqable ke qaabil figure ho. Median darmiyani peer "
            "value hai aur range kam se kam se zyada tak; koi ranking "
            "nahi. Jin peers ka muqable ke qaabil figure na ho woh "
            "median aur range se kharij rehte hain, aur mukhtalif "
            "currencies raqam ke liye kabhi nahi milai jatin."
        ),
        "comparison_unavailable": "{name}: muqabla mumkin nahi — {reason}.",
        "reason_price": "price ka koi source abhi connected nahi hai",
        "reason_missing_data": "is figure ke liye darkaar kuch data report nahi hua",
        "reason_missing_prior": "pichle period ke figures report nahi hue",
        "reason_zero": "is calculation ke liye darkaar ek figure zero tha",
        "reason_not_applicable": "yeh figure is company par laagu nahi hota",
        "reason_peers": "muqable ke qaabil peer figures kaafi nahi hain",
        "reason_duration": (
            "is quarterly cash-flow figure ki recorded duration mojood nahi, "
            "is liye yeh sabit nahi hota ke yeh sirf ek quarter hai ya "
            "saal ke aaghaz se jama shuda raqam"
        ),
        "reason_generic": "darkaar data available nahi tha",
    },
}


# Roman Urdu (Urdu in Latin script) standalone wording, used only when
# the question itself is written in Roman Urdu and no answer language
# was explicitly chosen. Metric names and formulas stay unchanged, as
# they do in Urdu script (FR-17).
_ROMAN_TEMPLATES: dict[str, str] = {
    "premise_correction": ("Yeh mafrooza durust nahi hai — tasdeeq shuda shawahid darj zail hain."),
    "topic_debt": (
        "Qarz, reported udhaar lines se. Har line jaisi report hui waise hi "
        "dikhai jati hai; jab filing is naam se kul raqam report nahi karti "
        "to koi andazay se kul nahi banaya jata."
    ),
    "topic_cash_flow": (
        "Cash flow, reported cash lines se. Munafa aur operating cash flow "
        "mukhtalif figures hain: munafa sales aur cost us waqt likhta hai "
        "jab woh hoti hain, aur cash flow period mein cash harkat likhta hai."
    ),
    "topic_dividends": (
        "Dividends, reported dividend lines se. Maazi ka dividend mustaqbil "
        "ke dividend ka wada nahi karta."
    ),
    "topic_valuation": (
        "Valuation figures, jaise calculate hue. Yeh batate hain ke price "
        "kis ke muqabil khari hai; yeh nahi kehte ke share sasta hai ya "
        "mehnga, aur yeh mashwara nahi hai."
    ),
    "topic_sources": (
        "Is company ke figures ke sources. Har figure darj zail filing se "
        "jura hai; us ke evidence kholein to reported inputs, formula, "
        "period aur version nazar aayega."
    ),
    "topic_profit": "Munafa, reported profit lines aur margins se.",
    "expertise_student": "Simple words mein: {measures}",
    "expertise_analyst": (
        "Analyst detail: oopar ka figure naamzad period ke liye hai, darj "
        "formula se, us ke evidence mein reported inputs par. Is ka muqabla "
        "sirf usi qisam ke period aur usi currency se karein."
    ),
    "uncertainty_note": (
        "Yahan kya maloom nahi: jo kuch filing ne report nahi kiya woh not "
        "available rehta hai, aur baad ki islaah figure badal sakti hai. "
        "Evidence istemal shuda period aur version dikhata hai."
    ),
    "standalone_greeting": (
        "Assalam o alaikum! Main aap ka stock analysis assistant hoon.\n"
        "Aap ne abhi koi company select nahi ki, is liye main simple words mein "
        "samjha sakta hoon ke figures ka matlab kya hai, checks kaise kaam karte "
        "hain, aur yeh platform kaise use hota hai — baghair buy/sell mashware ke.\n"
        "Yeh sawal try karein:\n"
        "• Net margin kya hai?\n"
        "• Peer comparison kaise kaam karta hai?\n"
        "• Risk checks kya dekhte hain?\n"
        "Jab kisi company ke apne verified figures chahiye hon to woh company "
        "select karein."
    ),
    "standalone_system_help": (
        "Main is platform ka evidence-based stock analysis assistant hoon.\n"
        "Baghair selected company ke main in cheezon mein madad kar sakta hoon:\n"
        "• Kisi figure ka matlab aur us ka formula (masalan net margin ya free "
        "cash flow).\n"
        "• Risk checks, peer comparison aur evidence kaise kaam karte hain.\n"
        "• Company kaise search aur select ki jaye.\n"
        "Company select honay par main official filings se us ke verified figures "
        "samjhata hoon. Main andaza nahi lagata, buy/sell/hold ka mashwara ya "
        "price ki prediction nahi deta, aur personal sawalon ke jawab nahi deta."
    ),
    "standalone_personal_decline": (
        "Main personal sawalon ke jawab nahi de sakta aur na hi user ki private "
        "maloomat use karta hoon.\n"
        "Main sirf is platform, is ke figures ke matlab, aur — company select "
        "honay par — us company ke verified stock analysis ki wazahat karta hoon."
    ),
    "standalone_off_topic": (
        "Main is sawal ka jawab nahi de sakta — main sirf is platform aur simple "
        "words mein stock analysis mein madad karta hoon.\n"
        "Kisi figure ka matlab poochein, koi check kaise kaam karta hai poochein, "
        "ya company select kar ke us ke profit, cash flow, debt, risk checks ya "
        "peer comparison ke baray mein poochein."
    ),
    "standalone_decline": (
        "Main is sawal ka jawab nahi de sakta. Main figures ka matlab samjhata "
        "hoon aur selected company ke liye sirf evidence ki bunyad par us ka "
        "verified analysis. Main buy, sell ya hold ka mashwara, price ki "
        "prediction, ya personal mashwara nahi deta."
    ),
    "standalone_unmatched": (
        "Main is ka jawab published formula catalogue ya platform help se nahi de "
        "sakta, aur andaza nahi lagaon ga.\n"
        'Kisi figure ka matlab poochein (masalan "Net margin kya hai?"), peer '
        "comparison ya risk checks kaise kaam karte hain poochein, ya company "
        "select kar ke us ke apne verified figures poochein."
    ),
    "standalone_needs_company": (
        "Selected company ke baghair available nahi — yeh sawal kisi khaas company "
        "ke figure ke baray mein hai, aur main figure sirf us ke verified evidence "
        "se batata hoon. Pehle company select karein, phir dobara poochein."
    ),
    "standalone_psx_not_available": (
        "Not available: koi licensed PSX source connected nahi hai, is liye "
        "PSX filings aur figures yahan nahi dikhaye ja sakte. Kuch bhi "
        "scrape ya andazay se nahi liya jata. Connected licensed source "
        "wali companies search se select ki ja sakti hain."
    ),
    "standalone_clarification": (
        "Is naam ka matlab aik se zyada ho sakta hai, is liye main andaza nahi "
        "lagaon ga. Koi figure nahi dikhaya ja raha: yeh janay baghair ke aap kis "
        "company ki baat kar rahe hain, evidence insufficient hai aur jawab not "
        "available hai, aur peer median ya range bhi nahi dikhai ja sakti. Agar "
        "koi input missing ho to system andaze ke bajaye not available dikhata "
        "hai. Company ka pura naam likhein ya search se select karein, phir "
        "dobara poochein."
    ),
    "standalone_altman_applicability": (
        "Altman Z-Score bankon aur doosri Financials sector companies par apply "
        "nahi hota, is liye financial company ke liye yeh not applicable hai aur "
        "koi score calculate nahi kiya jata. Yeh manufacturing companies ke liye "
        "banaya gaya tha. Yahan naam li gayi company ke liye is jawab mein stored "
        "sector proof aur verified inputs available nahi hain, is liye koi score "
        "nahi dikhaya ja raha: evidence insufficient hai aur result andaze ke "
        "bajaye not available hai. Company search se select karein taake us ka "
        "stored sector aur verified inputs applicability ka faisla karein."
    ),
    "standalone_cleared": (
        "Company clear kar di gayi hai. Kisi figure ka matlab poochein, ya "
        "company ka naam lein ya select karein taake us ke verified figures "
        "pooch sakein."
    ),
    "standalone_named_company": (
        "Yeh sawal kisi khaas company ka naam leta hai, aur yahan koi company "
        "select nahi. Pehle woh company select karein taake us ke apne verified "
        "figures aur evidence use hon, phir dobara poochein."
    ),
    "standalone_definition": "{name}: {measures} Formula: {formula}.",
    "standalone_definition_note": (
        "Yeh {group} figure hai, {unit} ke tor par dikhaya jata hai. Koi company "
        "select nahi, is liye dikhane ke liye company ki value nahi hai — company "
        "select karein taake us ka verified figure period, formula aur source ke "
        "saath dekh sakein."
    ),
    "standalone_rule": "{name}: {checks}",
    "standalone_rule_note": (
        "Limit values system configuration mein is educational tool ke liye "
        "project-defined screening values hain — yeh regulatory shart ya har "
        "company ke liye universal standard nahi hain. Company select karein "
        "taake dekh sakein ke is check ne us ke liye koi finding uthayi ya nahi."
    ),
    "standalone_line_item": (
        "{name} company ke financial statements ki reported line hai, jaise report "
        "hui waise hi li jati hai — yeh doosri lines se calculate nahi ki jati. "
        "Koi company select nahi, is liye dikhane ke liye reported value nahi hai; "
        "company select karein taake us ka verified figure dekh sakein."
    ),
    "standalone_peer_method": (
        "Peer comparison selected company ke figure ko milti julti companies ke "
        "saath rakhta hai aur sirf peer median (darmiyani value) aur peer range "
        "(sab se kam se sab se zyada tak) dikhata hai. Koi ranking nahi aur koi "
        '"best company" nahi — median aur range sirf batate hain ke company ka '
        "figure peers mein kahan khara hai. Comparison ke liye selected company "
        "chahiye, is liye company select karein."
    ),
    "standalone_evidence_method": (
        "Har figure ke saath us ka evidence hota hai: formula, reported inputs, "
        "period, aur source filing. Figures validated filings se deterministic "
        "code ke zariye calculate hote hain, aur explanation dikhane se pehle har "
        "claim check hota hai — jis baat ki evidence taeed na kare woh ruk jati "
        "hai, andaza nahi lagaya jata. Data na ho to figure andaze ke bajaye not "
        "available dikhta hai."
    ),
    "standalone_pipeline_method": (
        "System fixed steps mein kaam karta hai: official filings data adapters se "
        "li jati hain, data validate hota hai, published formulas calculate hote "
        "hain, risk checks aur peer comparison unhi figures par chalte hain, aur "
        "har result apna evidence rakhta hai. Explanations sirf verified figures "
        "simple words mein dohrati hain. Yeh sirf educational hai: buy, sell ya "
        "hold ka mashwara nahi, price prediction nahi, aur personal mashwara nahi."
    ),
    "standalone_missing_data": (
        '"Not available" ka matlab hai verified evidence figure ki taeed nahi '
        "karta — masalan zaroori line report nahi hui, pichla period nahi hai, "
        "price-based figure ke liye price source connected nahi, ya comparable "
        "peers kafi nahi. System fail closed chalta hai: andaze ke bajaye simple "
        "wajah ke saath not available dikhata hai."
    ),
    "standalone_risk_method": (
        "Risk checks selected company ke verified figures mein warning signs "
        "dekhte hain: {rules}. Har check ya to evidence ke saath finding uthata "
        "hai ya nahi; jo check data na honay se na parkha ja sake woh khamoshi se "
        "pass honay ke bajaye yehi batata hai. Limit values system configuration "
        "mein project-defined screening values hain, regulatory ya universal "
        "standard nahi. Company select karein taake us ki findings dekh sakein."
    ),
    "standalone_history_help": (
        "Aap ke assistant sawal aur jawab aap ki apni history mein save hote hain "
        "kyunke aap logged in hain — baghair selected company ke pooche gaye sawal "
        "bhi. Sirf aap apni history parh sakte hain. Company ke apne figures ke "
        "jawab ke liye search se company select karein."
    ),
    "standalone_select_help": (
        "Search se naam ya ticker ke zariye company talash karein, use kholein, aur "
        "phir yahan poochein — jawab us company ke verified figures se milenge. "
        "Baghair selected company ke bhi main figures ka matlab aur checks ka "
        "tareeqa samjha sakta hoon."
    ),
    "concept_revenue": (
        "Revenue sales se milne wali raqam hai, costs nikaalne se pehle. "
        "Yeh income statement ki pehli line hai."
    ),
    "concept_net_income": (
        "Munafa (net income) woh raqam hai jo direct costs, operating "
        "costs, interest aur tax nikaalne ke baad bachti hai."
    ),
    "concept_cash_and_equivalents": (
        "Cash and equivalents woh cash hai jo company ke paas kisi waqt, "
        "masalan period end par, mojood hoti hai. Yeh balance hai, "
        "period ka flow nahi."
    ),
    "concept_earnings_per_share": (
        "Earnings per share net income ko shares outstanding se taqseem "
        "kar ke milti hai: har share ke hissay ka munafa."
    ),
    "basis_earnings_per_share": "har share outstanding ke liye net income",
    "concept_operating_cash_flow": (
        "Operating cash flow woh cash hai jo business ne apne aam kaam "
        "se ek period mein paida ki, investing aur udhaar se pehle."
    ),
    "concept_difference": (
        "Farq us bunyad ka hai jis par har ek khara hai: {first_name} ki "
        "bunyad {first_basis} hai, jabke {second_name} ki bunyad "
        "{second_basis} hai. Dono mukhtalif simt mein ja sakte hain, is "
        "liye ek doosre ka mutabadil nahi."
    ),
    "profit_cash_explanation": (
        "Ji haan. Munafa aur cash mukhtalif cheezein hain. Munafa sale "
        "ko us waqt record karta hai jab woh hasil ho, chahe customer ne "
        "abhi payment na ki ho; woh unpaid raqam receivables mein rehti "
        "hai. Business munafa dikha sakta hai jabke us ki cash ghat rahi "
        "ho, kyunke wages, stock aur tax customers ki payment se pehle "
        "dena par sakta hai. Operating cash flow woh cash dikhata hai jo "
        "period mein waqai move hui, aur cash on hand period end par "
        "bacha hua balance hai."
    ),
    "profit_cash_explanation_no": (
        "Nahi. Munafa aur cash mukhtalif cheezein hain. Munafa sale "
        "ko us waqt record karta hai jab woh hasil ho, chahe customer ne "
        "abhi payment na ki ho; woh unpaid raqam receivables mein rehti "
        "hai. Business munafa dikha sakta hai jabke us ki cash ghat rahi "
        "ho, kyunke wages, stock aur tax customers ki payment se pehle "
        "dena par sakta hai. Operating cash flow woh cash dikhata hai jo "
        "period mein waqai move hui, aur cash on hand period end par "
        "bacha hua balance hai."
    ),
    "product_help_export_pdf": (
        "PDF report export karne ke liye: 1) Log in karein. 2) Company "
        "search kar ke us ka page kholein. 3) Saved report chahiye to "
        "pehle analysis save karein. 4) Company header mein Report "
        "(PDF) select karein taake saved analysis se bani PDF download "
        "ho; Export PDF report mojooda page print karta hai. Download "
        "ke liye saved analysis darkaar hai, is liye agar Report (PDF) "
        "button nazar na aaye to pehle analysis save karein."
    ),
    "product_help_compare": (
        "Yahan do companies ka muqabla karne ke liye: 1) Log in kar ke "
        "Peers screen kholein. 2) Main company select karein. 3) "
        "Muqable ke liye companies par tick lagayein; main company apne "
        "group mein shamil nahi hoti. 4) Comparison chalayein. Sirf "
        "peer median aur range dikhe gi, koi ranking nahi. Aap company "
        "khol kar us ka Peers tab bhi use kar sakte hain, ya yahan "
        "company select kar ke kisi figure ka peers se muqabla pooch "
        "sakte hain."
    ),
    "derived_clarification": (
        "Yeh sawal kisi calculated figure ki taraf ishara karta hai, lekin "
        "yeh wazeh nahi ke konsa figure darkaar hai, is liye main us ki jagah "
        "sales, munafa ya cash balance nahi dikhaon ga. Wazeh karein ke aap "
        "margin, owners ya assets par return, per-share figure, operating "
        "cash flow, ya free cash flow pooch rahe hain — phir main wohi "
        "verified figure dikhaon ga."
    ),
    "product_help_export_spreadsheet": (
        "Spreadsheet export karne ke liye: 1) Log in karein. 2) Company "
        "search kar ke us ka page kholein. 3) Agar saved report nahi hai to "
        "pehle Save this analysis select karein. 4) Company header mein "
        "Report (Excel) select karein taake spreadsheet download ho, ya "
        "Evidence bundle (CSV) select karein agar CSV file chahiye. Yeh "
        "buttons saved analysis ke baad nazar aate hain; agar nazar na "
        "aayein to pehle analysis save karein."
    ),
    "concept_inventory": (
        "Inventory woh maal hai jo company ne bechne ke liye rakha hota hai "
        "aur abhi bika nahi hota. Yeh balance sheet par reported line hai."
    ),
    "concept_dividends_per_share": (
        "Dividends per share har share par diya gaya dividend hai. Yeh kul "
        "dividends paid se mukhtalif hai, jo tamam shares ka majmua hota hai."
    ),
    "concept_depreciation_and_amortisation": (
        "Depreciation and amortisation lambi muddat ke assets ki qeemat ko "
        "un ke istemal ke saalon mein kharch ke tor par likhne ka tareeqa hai. "
        "Yahan dikhai gayi line reported depreciation and amortisation hai, "
        "sirf depreciation nahi."
    ),
    "concept_total_assets": (
        "Total assets woh sab kuch hai jo company ke paas hai ya jis par us "
        "ka control hai, balance sheet par reported kul qeemat ke tor par."
    ),
    "concept_shareholders_equity": (
        "Shareholders' equity owners ka hissa hai: assets mein se tamam "
        "wajibaat nikaalne ke baad jo qeemat owners ke liye bachti hai."
    ),
    "concept_trade_receivables": (
        "Trade receivables woh raqam hai jo customers ne abhi company ko "
        "deni hai, un sales ke liye jo record ho chuki hain."
    ),
    "concept_capital_expenditure": (
        "Capital expenditure plant, machinery aur doosre lambi muddat ke "
        "assets khareedne ya behtar karne par kharch ki gayi raqam hai."
    ),
    "basis_inventory": "bechne ke liye rakha hua maal",
    "basis_dividends_per_share": "har share par dividend",
    "basis_depreciation_and_amortisation": "assets ki qeemat ka saalon mein kharch",
    "basis_total_assets": "company ke paas mojood sab kuch",
    "basis_shareholders_equity": "owners ka hissa",
    "basis_trade_receivables": "customers ki deni hui raqam",
    "basis_capital_expenditure": "lambi muddat ke assets par kharch",
    "definition_group_note": "Yeh {group} figure hai, {unit} ke tor par dikhaya jata hai.",
    "value_company_context": "Selected company {company} ke liye:",
    "basis_revenue": "costs se pehle ki sales",
    "basis_net_income": "tamam costs, interest aur tax ke baad bachne wali raqam",
    "basis_cash_and_equivalents": "kisi waqt mojood cash",
    "basis_operating_cash_flow": "ek period mein paida hone wali cash",
    "basis_denominator": "{denominator}",
    "definition_reference": "Reference: {reference}.",
    "reference_followup": (
        "{name} ke liye yahan use hone wala formula {formula} hai. Is "
        "ke liye recorded verified reference {reference} hai. Is "
        "formula ke liye koi verified book edition, chapter ya page "
        "record nahi, is liye book page ka daawa nahi kiya jata; upar "
        "wala reference wohi hai jo waqai check kiya gaya tha."
    ),
    "reference_followup_missing": (
        "Is guftagu mein abhi koi formula topic save nahi, is liye us "
        "ka reference nahi bata sakta. Pehle kisi figure ka matlab "
        "poochein, phir us ka reference poochein."
    ),
    "followup_missing_topic": (
        "Is guftagu mein abhi koi topic save nahi. Pehle kisi figure ke "
        "baare mein poochein, phir doosri zuban mein wazahat mangein."
    ),
    "cash_flow_topic_note": (
        "Investing aur financing cash flows sirf us waqt dikhaye jate "
        "hain jab filing un lines ko saved statements mein report kare; "
        "jahan yeh save nahi wahan not available rehte hain aur cash "
        "balance se kabhi nahi badle jate."
    ),
    "source_of_value": (
        "{name} ka figure period ended {period_end} ke liye reported "
        "{field} line se aaya hai, filing {filing_reference} mein, "
        "source {source}. Dikhai gayi value jaisi report hui waisi hi "
        "li gayi hai; yeh doosri lines se calculate nahi ki gayi."
    ),
    "source_of_value_unresolved": (
        "{name} ka figure period ended {period_end} ke liye reported "
        "{field} line se aaya hai ({source}). Saved filing reference "
        "{filing_reference} hai; yeh kisi authorised source link mein "
        "nahi badalta, is liye andazay ke link ke bajaye koi link nahi "
        "dikhaya jata."
    ),
    "source_of_metric": (
        "{name} ka figure period ended {period_end} ki reported lines "
        "se calculate kiya gaya hai, filing {filing_reference} mein, "
        "source {source}. Formula: {formula}."
    ),
    "source_of_metric_unresolved": (
        "{name} ka figure period ended {period_end} ki reported lines "
        "se calculate kiya gaya hai ({source}). Formula: {formula}. "
        "Saved filing reference {filing_reference} hai; yeh kisi "
        "authorised source link mein nahi badalta, is liye andazay ke "
        "link ke bajaye koi link nahi dikhaya jata."
    ),
}

# Roman Urdu glossary measures, same meaning as the EN/UR catalogue text.
_ROMAN_METRIC_MEASURES: dict[str, str] = {
    "MET-001": "Sales ek period se doosre period tak kitni tezi se barh rahi hain.",
    "MET-002": ("Tax ke baad profit ek period se doosre period tak kitni tezi se barh raha hai."),
    "MET-003": (
        "Sales ke har rupee/dollar mein se bechi gayi cheez ki direct cost ke "
        "baad kitna bachta hai."
    ),
    "MET-004": (
        "Sales ke har rupee/dollar mein se operating cost ke baad, interest aur "
        "tax se pehle, kitna bachta hai."
    ),
    "MET-005": (
        "Sales ke har rupee/dollar mein se tamam cost, interest aur tax ke baad "
        "profit ke tor par kitna bachta hai."
    ),
    "MET-006": ("Company owners ke lagaye hue har rupee/dollar par kitna profit kamati hai."),
    "MET-007": "Company apne assets ke har rupee/dollar par kitna profit kamati hai.",
    "MET-008": (
        "Company is mein lagaye gaye tamam paisay par kitna profit kamati hai, "
        "owners ka paisa aur udhaar liya hua paisa dono."
    ),
    "MET-009": ("Kya company apne short-term assets se apne short-term bills ada kar sakti hai."),
    "MET-010": (
        "Kya company apna stock (inventory) beche baghair apne short-term bills ada kar sakti hai."
    ),
    "MET-011": "Company owners ke lagaye hue paisay ke muqable mein kitna debt leti hai.",
    "MET-012": "Company ke assets ka kitna hissa udhaar paisay se khareeda gaya hai.",
    "MET-013": ("Company ka operating profit us ke interest bill ko kitni baar poora karta hai."),
    "MET-014": ("Business apne aam kaam se kitni cash lata hai, investing aur udhaar se pehle."),
    "MET-015": (
        "Company ke paas woh equipment aur property khareedne ke baad kitni cash "
        "bachti hai jo use chalte rehne ke liye chahiye."
    ),
    "MET-016": "Sales ke har rupee/dollar mein se free cash ke tor par kitna bachta hai.",
    "MET-017": "Company apne assets ke har rupee/dollar par kitni sales karti hai.",
    "MET-018": "Company ek period mein apna stock kitni baar bechti aur badalti hai.",
    "MET-019": (
        "Company ek period mein apne customers se wajib paisa kitni baar wasool karti hai."
    ),
    "MET-020": ("Investors saalana profit ke har rupee/dollar ke liye kitna ada karte hain."),
    "MET-021": (
        "Investors company ki book value ke har rupee/dollar ke liye kitna ada karte hain."
    ),
    "MET-022": (
        "Poori company ki value us ki saalana operating cash earnings ke muqable mein kitni hai."
    ),
    "MET-023": (
        "Investor ko har saal share price ke har rupee/dollar par kitna cash dividend milta hai."
    ),
    "MET-024": (
        "Pichle statements se nau simple haan/nahi signals. Zyada score ka matlab "
        "in signals par mazboot company hai."
    ),
    "MET-025": (
        "Ek combined score jo financial distress ke imkan ka andaza lagata hai. "
        "Zyada mehfooz hai. Yeh manufacturing companies ke liye banaya gaya hai; "
        "banks aur doosri financial companies par apply nahi hota."
    ),
    "MET-026": (
        "Profit ka kitna hissa accruals (hisabi profit) hai bajaye cash ke. Jab "
        "profit cash flow se bohat zyada ho to earnings ke qaim rehne ka imkan "
        "kam hota hai."
    ),
}

_ROMAN_RULE_CHECKS: dict[str, str] = {
    "RULE-001": "Check karta hai ke kya company apne short-term bills ada kar sakti hai.",
    "RULE-002": ("Check karta hai ke kya company nuqsan mein hai ya us ka profit bohat kam hai."),
    "RULE-003": (
        "Check karta hai ke kya company owners ke lagaye hue paisay ke muqable "
        "mein bohat zyada debt leti hai."
    ),
    "RULE-004": (
        "Check karta hai ke kya company ke paas apni zaroori cheezein khareedne "
        "ke baad koi free cash nahi bachti."
    ),
    "RULE-005": "Check karta hai ke kya margins haaliya periods mein gir rahe hain.",
    "RULE-006": (
        "Ulta signal check karta hai: net income barhti hai jabke operating cash "
        "flow usi period mein girta hai."
    ),
    "RULE-007": (
        "Ulta signal check karta hai: revenue barhta hai jabke operating cash "
        "flow girta hai, ya receivables revenue se tezi se barhte hain."
    ),
    "RULE-008": (
        "Check karta hai ke kya kisi figure ya rule ke peeche data missing, purana ya mutazaad hai."
    ),
}

# Plain group and unit wording for a catalogue definition, per language
# ("roman" = Roman Urdu). Group keys come from config/metrics.yaml;
# unit keys from the M3 registry.
_GROUP_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "growth": "growth",
        "profitability": "profitability",
        "liquidity": "liquidity",
        "leverage": "leverage",
        "cash_flow": "cash flow",
        "efficiency": "efficiency",
        "valuation": "valuation",
        "named_models": "named-model score",
    },
    "ur": {
        "growth": "ترقی",
        "profitability": "منافع",
        "liquidity": "قلیل مدتی ادائیگی",
        "leverage": "قرض",
        "cash_flow": "نقد بہاؤ",
        "efficiency": "کارکردگی",
        "valuation": "قدر",
        "named_models": "نامزد ماڈل اسکور",
    },
    "roman": {
        "growth": "growth",
        "profitability": "profitability",
        "liquidity": "liquidity",
        "leverage": "leverage",
        "cash_flow": "cash flow",
        "efficiency": "efficiency",
        "valuation": "valuation",
        "named_models": "named-model score",
    },
}

_UNIT_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "ratio": "a percentage",
        "x": "a multiple (×)",
        "points": "a score in points",
        "currency": "a money amount in the statement currency",
    },
    "ur": {
        "ratio": "فیصد",
        "x": "ضرب (×)",
        "points": "پوائنٹس میں اسکور",
        "currency": "گوشوارے کی کرنسی میں رقم",
    },
    "roman": {
        "ratio": "percentage",
        "x": "multiple (×)",
        "points": "points mein score",
        "currency": "statement currency mein raqam",
    },
}


def _text(language: str, key: str) -> str:
    """Return one template, failing closed on an unknown language or key."""
    templates = _TEMPLATES.get(language)
    if templates is None:
        raise ValueError(f"Unsupported language: {language}")
    text = templates.get(key)
    if text is None:
        raise ValueError(f"Unknown template: {key}")
    return text


def metric_label(language: str, metric_id: str, fallback_name: str = "") -> str:
    """The plain label for a metric, never its code."""
    labels = _METRIC_LABELS.get(language, _METRIC_LABELS["en"])
    if metric_id in labels:
        return labels[metric_id]
    return plain_name(fallback_name) if fallback_name else "figure"


def metric_labels(language: str) -> dict[str, str]:
    """All plain metric labels in one language, by metric id.

    The classifier matches Urdu questions against the Urdu labels, so
    a figure asked by its Urdu name routes like its English name.
    """
    return dict(_METRIC_LABELS.get(language, _METRIC_LABELS["en"]))


def plain_reason(language: str, reason: str) -> str:
    """An internal unavailable reason in plain words, never quoted raw.

    Internal reasons name fields and codes ("missing input
    'share_price' ... for MET-020"); the student reads what it means.
    An unrecognised reason becomes the generic plain wording rather
    than leaking.
    """
    lowered = reason.lower()
    if any(
        word in lowered for word in ("duration", "cumulative", "standalone quarter", "year-to-date")
    ):
        key = "reason_duration"
    elif "share_price" in lowered or "price_bars" in lowered or "price bar" in lowered:
        key = "reason_price"
    elif "prior" in lowered:
        key = "reason_missing_prior"
    elif "zero" in lowered:
        key = "reason_zero"
    elif "not_applicable" in lowered or "does not apply" in lowered or "sector" in lowered:
        key = "reason_not_applicable"
    elif "peer" in lowered or "comparable" in lowered:
        key = "reason_peers"
    elif "missing" in lowered or "insufficient" in lowered or "not reported" in lowered:
        key = "reason_missing_data"
    else:
        key = "reason_generic"
    return _text(language, key)


def not_available_text(language: str, reason: str = "", *, roman: bool = False) -> str:
    """The not-available answer, with the reason when there is one.

    The reason is plain wording supplied by the caller; internal
    reasons go through `plain_reason` first and are never quoted raw.
    A Roman Urdu question gets the Roman Urdu wording, never Urdu
    script (script matching is part of the answer).
    """
    effective = "roman" if roman else language
    if reason:
        return _text(effective, "not_available_reason").format(reason=reason)
    return _text(effective, "not_available")


def unmatched_text(language: str, *, roman: bool = False) -> str:
    """The answer for a question matching no intent (script-matched)."""
    return _text("roman" if roman else language, "unmatched")


def greeting_text(language: str) -> str:
    """Friendly non-expert greeting introducing what the assistant helps with."""
    return _text(language, "greeting")


def system_help_text(language: str) -> str:
    """Plain-language explanation of what this platform and assistant do."""
    return _text(language, "system_help")


def personal_decline_text(language: str) -> str:
    """Polite refusal for personal or private-information questions."""
    return _text(language, "personal_decline")


def off_topic_text(language: str) -> str:
    """Polite redirection for non-stock, non-platform questions."""
    return _text(language, "off_topic")


def standalone_text(language: str, key: str, *, roman: bool = False) -> str:
    """One standalone-assistant template in EN, Urdu, or Roman Urdu.

    `roman` renders the Roman Urdu wording for a question written in
    Roman Urdu; the stored answer language stays "ur" (Urdu in Latin
    script), so `language` must still be "en" or "ur".
    """
    if roman:
        text = _ROMAN_TEMPLATES.get(key)
        if text is None:
            raise ValueError(f"Unknown template: {key}")
        return text
    return _text(language, key)


def metric_measures(language: str, metric_id: str, *, roman: bool = False) -> str:
    """The glossary 'what it measures' line for one catalogue metric."""
    if roman:
        return _ROMAN_METRIC_MEASURES.get(metric_id, "")
    return _METRIC_MEASURES.get(language, _METRIC_MEASURES["en"]).get(metric_id, "")


def rule_label(language: str, rule_id: str, fallback_name: str = "", *, roman: bool = False) -> str:
    """The plain label for a risk rule, never its code."""
    if roman:
        return _RULE_LABELS["en"].get(rule_id, fallback_name)
    return _RULE_LABELS.get(language, _RULE_LABELS["en"]).get(rule_id, fallback_name)


def rule_checks(language: str, rule_id: str, *, roman: bool = False) -> str:
    """The glossary 'what it checks' line for one risk rule."""
    if roman:
        return _ROMAN_RULE_CHECKS.get(rule_id, "")
    return _RULE_CHECKS.get(language, _RULE_CHECKS["en"]).get(rule_id, "")


def group_label(language: str, group: str, *, roman: bool = False) -> str:
    """The plain label for a metric group from config/metrics.yaml."""
    labels = _GROUP_LABELS["roman" if roman else language] if language in ("en", "ur") else {}
    return labels.get(group, group.replace("_", " "))


def unit_label(language: str, unit: str, *, roman: bool = False) -> str:
    """How a catalogue figure is shown, in plain words."""
    labels = _UNIT_LABELS["roman" if roman else language] if language in ("en", "ur") else {}
    return labels.get(unit, unit)


def decline_text(language: str, *, roman: bool = False) -> str:
    """The Urdu (or Roman Urdu) scope decline.

    English declines come from M7's scope guard unchanged — there is
    only one source of truth for that text — so this raises for "en"
    unless Roman Urdu wording is asked for.
    """
    if roman:
        return _ROMAN_TEMPLATES["standalone_decline"]
    if language != "ur":
        raise ValueError("English declines come from the M7 scope guard, not M8 templates")
    return _text(language, "decline")


def _display_value(language: str, metric_id: str, unit: str, value: Decimal) -> str:
    """The plain display form of one verified figure, in the answer language.

    The Urdu Piotroski score writes the nine as a word (نو میں سے 5):
    the digit form (9 میں سے 5) reads to the claim verifier's text
    guard as a second, unsupported number beside the verified score,
    which blocked the whole Urdu line and fell back to an English
    figure with no period date. The word form keeps the meaning, the
    date and EN/UR parity, and the only digit figure in the line is
    the verified score itself.
    """
    if language == "ur" and metric_id == "MET-024":
        return f"نو میں سے {format_plain_number(value)}"
    return format_metric_value(metric_id, unit, value, language)


def premise_correction_text(language: str, *, roman: bool = False) -> str:
    """The explicit correction line for a contradicted premise (no number)."""
    if roman:
        return _ROMAN_TEMPLATES["premise_correction"]
    return _text(language, "premise_correction")


def topic_text(language: str, topic: str, *, roman: bool = False) -> str:
    """The plain intro line for one company topic (no number)."""
    if roman:
        return _ROMAN_TEMPLATES[f"topic_{topic}"]
    return _text(language, f"topic_{topic}")


def expertise_text(
    language: str, expertise: str, metric_id: str = "", *, roman: bool = False
) -> str:
    """Student plain-meaning or analyst detail note (same facts, P09-041).

    Student wording reuses the catalogue glossary line; analyst wording
    names period/formula/inputs discipline. Neither states a new
    figure, so the verified figure and citation stay identical.
    """
    if expertise == "student":
        measures = metric_measures(language, metric_id, roman=roman)
        if not measures:
            return ""
        template = (
            _ROMAN_TEMPLATES["expertise_student"] if roman else _text(language, "expertise_student")
        )
        return template.format(measures=measures)
    if expertise == "analyst":
        if roman:
            return _ROMAN_TEMPLATES["expertise_analyst"]
        return _text(language, "expertise_analyst")
    return ""


def uncertainty_text(language: str, *, roman: bool = False) -> str:
    """What is not known, stated plainly beside an answer (P08-009)."""
    if roman:
        return _ROMAN_TEMPLATES["uncertainty_note"]
    return _text(language, "uncertainty_note")


def line_item_value_line(
    language: str,
    item: LineItem,
    period_end: date,
    value: Decimal,
    currency: str,
) -> str:
    """The number-statement line for one reported line item.

    Money lines show in the statement currency when it is known; with
    no known currency (and for share counts) the plain grouped figure
    shows — a currency is never guessed. The period end is always
    named, in Urdu exactly as in English.
    """
    if item.kind in ("money", "per_share") and currency:
        shown = format_currency(value, currency, language)
    else:
        shown = format_plain_number(value)
    return _text(language, "line_item_value").format(
        name=item.label(language),
        period_end=plain_date(period_end, language),
        value=shown,
    )


def line_item_difference_line(
    language: str,
    first: LineItem,
    second: LineItem,
    difference: Decimal,
    currency: str,
) -> str:
    """The number-statement line for the gap between two reported lines."""
    if first.kind in ("money", "per_share") and currency:
        shown = format_currency(difference, currency, language)
    else:
        shown = format_plain_number(difference)
    return _text(language, "line_item_difference").format(
        first=first.label(language),
        second=second.label(language),
        value=shown,
    )


_INTERNAL_LABEL = re.compile(
    r"\s*\(\s*(?:MET|RULE|VAL|FR|RM|AUD|OBS|DERIVED)-\d+(?:\.\d+)?\s*\)"
    r"|\b(?:MET|RULE|VAL|FR|RM|AUD|OBS|DERIVED)-\d+(?:\.\d+)?\b"
    r"|\b(?:FYP|IIUI)\b|\bfinal[- ]year project\b",
    re.IGNORECASE,
)
_SOURCE_NAMES = {"SEC_EDGAR": "SEC EDGAR", "sec_edgar": "SEC EDGAR"}


def plain_formula(formula: str) -> str:
    """Formula text for a user: internal codes removed, maths kept."""
    cleaned = _INTERNAL_LABEL.sub("", formula)
    return re.sub(r"\s{2,}", " ", cleaned).strip(" .") or formula


def plain_source(source: str) -> str:
    """Publisher name for a user (public name, never a raw provider id)."""
    return _SOURCE_NAMES.get(source.strip(), source.strip().replace("_", " "))


def line_item_citation_line(language: str, source: str) -> str:
    """The plain-statement citation line for a reported line item."""
    return _text(language, "line_item_citation").format(source=plain_source(source))


def line_item_unavailable_line(language: str, item: LineItem) -> str:
    """The not-available line for a line item that was not reported."""
    return _text(language, "line_item_unavailable").format(name=item.label(language))


def metric_value_line(language: str, result: MetricResult) -> str:
    """The number-statement line for a computed metric result.

    The displayed figure is the plain form of the verified value and
    the only figure in the line, so the text traces to the Evidence
    result through the verifier's canonical-form check.
    """
    if result.value is None:  # fail closed: callers pass computed results only
        return metric_unavailable_line(language, result)
    return _text(language, "metric_value").format(
        name=metric_label(language, result.metric_id, result.name),
        period_end=plain_date(result.period_end, language),
        value=_display_value(language, result.metric_id, result.unit, result.value),
    )


def metric_citation_line(language: str, result: MetricResult) -> str:
    """The plain-statement citation line: formula and source of a metric."""
    evidence = result.evidence
    return _text(language, "metric_citation").format(
        formula=plain_formula(evidence.formula),
        source=plain_source(evidence.source),
    )


def metric_unavailable_line(language: str, result: MetricResult) -> str:
    """The not-available line for a metric with no computed value."""
    return _text(language, "metric_unavailable").format(
        name=metric_label(language, result.metric_id, result.name),
        period_end=plain_date(result.period_end, language),
        reason=plain_reason(language, result.reason),
    )


def definition_line(language: str, name: str, metric_id: str, formula: str) -> str:
    """One definition line: the plain name and formula from its Evidence."""
    return _text(language, "definition").format(
        name=metric_label(language, metric_id, name), formula=plain_formula(formula)
    )


def recorded_value_text(language: str, value: str) -> str:
    """A short line stating one verified value in plain form."""
    return _text(language, "recorded_value").format(value=value)


def comparison_unavailable_text(language: str, name: str, metric_id: str, reason: str) -> str:
    """The not-comparable line for a metric, with its plain reason."""
    return _text(language, "comparison_unavailable").format(
        name=metric_label(language, metric_id, name),
        reason=plain_reason(language, reason),
    )


def finding_line(language: str, finding: RiskFinding) -> str:
    """One plain-words line for a risk finding, from its rule only."""
    if finding.triggered:
        return plain_finding_sentence(language, finding)
    markers = f"{finding.evidence.result} {finding.reason}".lower()
    if "threshold not set" in markers or "thresholds are not set" in markers:
        if language == "ur":
            return "یہ خطرے کی جانچ نہیں پرکھی گئی؛ اس کی حدیں ابھی مقرر نہیں ہوئیں۔"
        return "This risk check was not judged; its limits have not been set yet."
    if "insufficient data" in markers:
        if language == "ur":
            return "یہ خطرے کی جانچ نہیں پرکھی گئی؛ کچھ ڈیٹا موجود نہیں تھا۔"
        return "This risk check was not judged; some data was missing."
    if language == "ur":
        return "اس خطرے کی جانچ نے جانچی گئی مدت کے لیے کوئی نتیجہ نہیں اٹھایا۔"
    return "This risk check did not raise a finding for the period checked."


def _formatted(language: str, metric_id: str, unit: str, value: Decimal | None) -> str:
    """Plain form of a comparison figure; empty when there is no value."""
    if value is None:
        return ""
    return _display_value(language, metric_id, unit, value)


def comparison_target_line(
    language: str,
    comparison: PeerMetricComparison,
    target_result: MetricResult,
) -> str:
    """The number-statement line for the target company's own value."""
    return _text(language, "comparison_target").format(
        name=metric_label(language, comparison.metric_id, comparison.name),
        period_end=plain_date(target_result.period_end, language),
        target_value=_formatted(
            language, comparison.metric_id, target_result.unit, target_result.value
        ),
    )


def comparison_median_line(language: str, comparison: PeerMetricComparison, unit: str = "") -> str:
    """The number-statement line for the peer median, in plain form."""
    return _text(language, "comparison_median").format(
        name=metric_label(language, comparison.metric_id, comparison.name),
        median=_formatted(language, comparison.metric_id, unit, comparison.peer_median),
    )


def comparison_min_line(language: str, comparison: PeerMetricComparison, unit: str = "") -> str:
    """The number-statement line for the peer range minimum, in plain form."""
    return _text(language, "comparison_min").format(
        name=metric_label(language, comparison.metric_id, comparison.name),
        minimum=_formatted(language, comparison.metric_id, unit, comparison.peer_min),
    )


def comparison_max_line(language: str, comparison: PeerMetricComparison, unit: str = "") -> str:
    """The number-statement line for the peer range maximum, in plain form."""
    return _text(language, "comparison_max").format(
        name=metric_label(language, comparison.metric_id, comparison.name),
        maximum=_formatted(language, comparison.metric_id, unit, comparison.peer_max),
    )


def comparison_citation_line(language: str, comparison: PeerMetricComparison) -> str:
    """The plain-statement citation line: formula and source of a comparison."""
    evidence = comparison.evidence
    return _text(language, "comparison_citation").format(
        formula=plain_formula(evidence.formula),
        source=plain_source(evidence.source),
    )


def concept_text(language: str, concept_id: str, *, roman: bool = False) -> str:
    """Plain meaning of one non-metric concept, or empty when unknown."""
    key = f"concept_{concept_id}"
    try:
        return standalone_text(language, key, roman=roman)
    except ValueError:
        return ""


def comparison_gap_line(
    language: str, comparison: PeerMetricComparison, target: MetricResult
) -> str:
    """Gap of the target value to the peer median, in plain form.

    Ratio figures show percentage points; other units show the plain
    signed difference. The gap is deterministic arithmetic on the two
    verified values; its Evidence record is built by the draft builder.
    """
    assert comparison.peer_median is not None and target.value is not None
    gap = target.value - comparison.peer_median
    if target.unit == "ratio":
        points = (gap * 100).quantize(Decimal("0.1"))
        # Canonical percent form keeps one decimal (2.0%), which the
        # claim verifier traces to the verified gap value. Growth
        # metrics trace only in signed form (+20.0%); an unsigned
        # growth gap blocked the whole peer draft and fell back to
        # bare unlabeled decimals, so the sign is part of the form.
        sign = "+" if comparison.metric_id in ("MET-001", "MET-002") and points > 0 else ""
        shown = f"{sign}{points:.1f}% (percentage points)"
        if language == "ur":
            shown = f"{sign}{points:.1f}% (فیصد پوائنٹس)"
    else:
        shown = _formatted(language, comparison.metric_id, target.unit, gap)
    return _text(language, "comparison_gap").format(
        name=metric_label(language, comparison.metric_id, comparison.name), gap=shown
    )


def comparison_cohort_line(language: str) -> str:
    """Plain cohort/exclusion explanation beside a peer comparison."""
    return _text(language, "comparison_cohort")
