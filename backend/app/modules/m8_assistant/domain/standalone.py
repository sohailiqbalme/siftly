"""Deterministic standalone (no-company) assistant answers (FR-12).

One job: answer an educational, methodology, or product-help question
when no company is selected, from published resources only — the
formula catalogue (`config/metrics.yaml` names/groups plus the M3
registry formula text, through M3's `api.py`), the glossary wording in
`templates.py` (mirrored from packages/i18n and drift-tested), and the
risk-rule names in `config/risk_rules.yaml`. No LLM runs here, no
company figure is ever stated, and a company-specific question gets
an honest not-available answer asking for a company first. Advice,
prediction, and personalised questions are declined by the same M7
scope guard as the company path, plus Roman Urdu advice phrasing.

Language: English and Urdu script come from the templates; a question
written in Roman Urdu (Urdu in Latin script) is answered in Roman
Urdu when the caller did not explicitly choose a language. The stored
answer language for Roman Urdu is "ur".
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Literal

from app.contracts.assistant import AssistantLanguage, ClaimCheckResult, VerifiedExplanation
from app.contracts.evidence import Evidence
from app.core.config import load_domain_config
from app.modules.m3_analysis.api import MetricCatalogueEntry, list_metric_catalogue
from app.modules.m7_explain_verify.api import check_question_scope
from app.modules.m8_assistant.domain import query_guard, templates
from app.modules.m8_assistant.domain.classifier import classify_question
from app.modules.m8_assistant.domain.entity_aliases import resolve_entities
from app.modules.m8_assistant.domain.knowledge import load_knowledge_base
from app.modules.m8_assistant.domain.line_items import line_item
from app.modules.m8_assistant.domain.retrieval import (
    RetrievalContext,
    bounded_claim,
    search,
)

Script = Literal["roman", "ur"]

# Roman Urdu marker words: a question carrying several of these (or one
# strong phrase) is Roman Urdu, not English with a stray word. Metric
# names stay English in Roman Urdu questions ("net margin kya hai").
_ROMAN_STRONG_PHRASES: tuple[str, ...] = (
    "kya hai",
    "kya hota hai",
    "kya hoti hai",
    "ka matlab",
    "matlab kya",
    "kaise kaam karta",
    "kaise calculate",
    "calculate kaise",
    "samjhao",
    "samjha do",
    "chahiye",
    "kaun hain",
    "kaun hoon",
    "kaise hain",
    "kahan se",
    "baghair",
    "mujhe",
    "aap ka",
    "yeh kya",
    "assalam",
    "alaikum",
    "shukriya",
    "kaun ho",
    "kaise ho",
)
_ROMAN_WORDS: frozenset[str] = frozenset(
    {
        "kya",
        "hai",
        "hain",
        "kaise",
        "kyun",
        "kab",
        "kahan",
        "kaun",
        "mera",
        "meri",
        "mujhe",
        "aap",
        "yeh",
        "woh",
        "aur",
        "bhi",
        "nahi",
        "karna",
        "karo",
        "karein",
        "hota",
        "hoti",
        "matlab",
        "samjhao",
        "chahiye",
        "munafa",
        "qarz",
        "mehngai",
        "kam",
        "hua",
        "hui",
        "kitna",
        "kitni",
        "dikhao",
        "saboot",
        "khulasa",
        "muqabla",
        "khatra",
        "shukriya",
        "madad",
        "baghair",
        "tum",
        "ho",
        "select",
        "company",
    }
)
# "select"/"company" alone are English too; they only count with the
# Urdu markers above, never on their own (see detect_script).
_ROMAN_WEAK_WORDS: frozenset[str] = frozenset({"select", "company"})

_URDU_SCRIPT = re.compile(r"[\u0600-\u06FF]")

# Roman Urdu advice/prediction phrasing the M7 scope guard does not
# carry: "khareedna chahiye" (should buy), "bech dun" (shall I sell),
# "invest karna chahiye", "mashwara" (advice), "price barhegi" (will
# the price rise). Advice-anchored only, like the M7 guard.
_ROMAN_ADVICE_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:khareedna|kharidna|bechna|baichna|invest\s+karna|hold\s+karna)\s+chahiye\b",
        r"\bkya\s+(?:main|mujhe|hum)\b[^?]*\b(?:khareed|kharid|bech|baich|invest)\w*\b",
        r"\b(?:khareed|kharid|bech|baich)\s+(?:dun|loon|lu|lein)\b",
        r"\bmashwara\b",
        r"\bsifarish\b",
        r"\bprice\s+(?:barhegi|badhegi|giregi|upar\s+jayegi|neeche\s+jayegi)\b",
        r"\bmera\s+portfolio\b",
    )
)

# Methodology / product-help topics, matched on plain keywords in
# English, Urdu script, and Roman Urdu. Order matters: the first
# topic whose words appear wins, so specific topics (peer, evidence,
# missing data) precede the general pipeline wording.
_TOPICS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "standalone_peer_method",
        (
            "peer",
            "median",
            "موازنہ",
            "ہم عصر",
            "muqabla",
            "compare with similar",
            "similar companies",
        ),
    ),
    (
        "standalone_missing_data",
        (
            "not available",
            "missing data",
            "insufficient data",
            "why is it unavailable",
            "دستیاب نہیں",
            "available nahi",
            "data missing",
            "data kyun nahi",
        ),
    ),
    (
        "standalone_evidence_method",
        (
            "evidence",
            "verified",
            "verifier",
            "source of",
            "where does the data",
            "where do you get",
            "data source",
            "شواہد",
            "تصدیق",
            "ماخذ",
            "data kahan se",
            "saboot",
            "source kya hai",
        ),
    ),
    (
        "standalone_history_help",
        (
            "my history",
            "question history",
            "assistant history",
            "saved question",
            "my questions",
            "تاریخ",
            "history kahan",
            "sawal save",
        ),
    ),
    (
        "standalone_select_help",
        (
            "select a company",
            "choose a company",
            "find a company",
            "search for a company",
            "how do i start",
            "کمپنی منتخب",
            "company select",
            "company kaise",
            "company talash",
            "shuru kaise",
        ),
    ),
    (
        "standalone_pipeline_method",
        (
            "how does this work",
            "how does the system",
            "how does it work",
            "methodology",
            "how are figures calculated",
            "how is this calculated",
            "یہ سسٹم کیسے",
            "طریقہ کار",
            "system kaise kaam",
            "yeh kaise kaam",
            "tareeqa",
        ),
    ),
)

# Words that ask what a risk check means, rather than for a company's
# findings. A bare findings question without a company is
# company-specific and needs a company first.
_RULE_MEANING_WORDS: tuple[str, ...] = (
    "what is",
    "what does",
    "meaning",
    "define",
    "explain",
    "check",
    "checks",
    "کیا ہے",
    "کیا مطلب",
    "جانچ",
    "kya hai",
    "kya hota",
    "matlab",
    "samjhao",
    "check karta",
    "check karti",
)


def detect_script(question: str) -> Script | None:
    """Return "ur" for Urdu script, "roman" for Roman Urdu, else None.

    Urdu script is unambiguous. Roman Urdu needs one strong phrase or
    at least two marker words, so an English question that merely
    mentions a company or selecting one stays English.
    """
    if _URDU_SCRIPT.search(question):
        return "ur"
    lowered = question.lower()
    if any(phrase in lowered for phrase in _ROMAN_STRONG_PHRASES):
        return "roman"
    words = set(re.findall(r"[a-z']+", lowered))
    markers = (words & _ROMAN_WORDS) - _ROMAN_WEAK_WORDS
    if len(markers) >= 2:
        return "roman"
    return None


def _answer(
    text: str,
    language: AssistantLanguage,
    mode: Literal["deterministic_fallback", "scope_declined"] = "deterministic_fallback",
    *,
    claims: list[ClaimCheckResult] | None = None,
    cited_evidence: list[Evidence] | None = None,
) -> VerifiedExplanation:
    """One standalone answer: deterministic text, evidence when retrieved.

    Template answers state no company figure and cite nothing. A
    retrieved knowledge answer binds its sentence to the entry's
    Evidence record, so the source panel shows collection, section
    and version (P08-010, P09-019).
    """
    return VerifiedExplanation(
        answer_text=text,
        mode=mode,
        language=language,
        claims=claims or [],
        cited_evidence=cited_evidence or [],
        generated_at=datetime.now(UTC),
    )


def _retrieval_answer(
    question: str, language: AssistantLanguage, *, roman: bool
) -> VerifiedExplanation | None:
    """Answer from repo-owned knowledge retrieval, or None.

    Permission-filtered (authenticated caller, public/authenticated
    entries), relevance-floored, and bound to entry evidence. Roman
    Urdu questions get the entry's Roman Urdu body, Urdu script the
    Urdu body, English the English body — the answer language is
    bound to the question script (P09-039). A retrieval failure is
    not-available, never a guessed answer (fault isolation).
    """
    try:
        base = load_knowledge_base()
        hits = search(
            base,
            question,
            RetrievalContext(user_id="standalone", authenticated=True),
            limit=1,
        )
    except Exception:
        return None
    if not hits:
        return None
    hit = hits[0]
    entry = hit.entry
    body = bounded_claim(entry, "roman" if roman else language)
    if not body:
        return None
    collection = base.collection(entry.collection)
    evidence = Evidence(
        source=f"Knowledge collection: {collection.title if collection else entry.collection}",
        filing_or_field=f"{entry.id} / {entry.section}",
        formula="repo-owned knowledge entry",
        inputs={
            "collection": entry.collection,
            "version": entry.version,
            "valid_from": entry.valid_from.isoformat(),
            "license_status": collection.license_status if collection else "unknown",
            "licence_label": hit.licence_label,
            "internal_use_only": "true" if hit.internal_use_only else "false",
            "retrieval_method": hit.method_label,
        },
        timestamp=datetime.now(UTC),
        version=entry.version,
        result=entry.title,
        output_label="system_calculated",
    )
    claim = ClaimCheckResult(
        claim_text=body,
        supported=True,
        supporting_evidence_index=0,
        reason=f"bound to knowledge entry {entry.id}",
    )
    return _answer(body, language, claims=[claim], cited_evidence=[evidence])


def _definition_answer(
    entries: list[MetricCatalogueEntry],
    language: AssistantLanguage,
    *,
    roman: bool,
    needs_company_first: bool = False,
) -> VerifiedExplanation:
    """A catalogue definition per named metric, from published wording.

    With `needs_company_first` the question asked for a value: the
    honest not-available line comes first and the definition follows
    as the educational part — still no company figure.
    """
    lines: list[str] = []
    if needs_company_first:
        lines.append(templates.standalone_text(language, "standalone_needs_company", roman=roman))
    for entry in entries:
        lines.append(
            templates.standalone_text(language, "standalone_definition", roman=roman).format(
                name=templates.metric_label(
                    "en" if roman else language, entry.metric_id, entry.name
                ),
                measures=templates.metric_measures(language, entry.metric_id, roman=roman),
                formula=entry.formula,
            )
        )
        lines.append(
            templates.standalone_text(language, "standalone_definition_note", roman=roman).format(
                group=templates.group_label(language, entry.group, roman=roman),
                unit=templates.unit_label(language, entry.unit, roman=roman),
            )
        )
    return _answer("\n".join(lines), language)


def _risk_rules() -> list[tuple[str, str]]:
    """(rule id, config name) pairs from config/risk_rules.yaml, in order."""
    rules = load_domain_config("risk_rules.yaml").get("rules", [])
    pairs: list[tuple[str, str]] = []
    if isinstance(rules, list):
        for rule in rules:
            if isinstance(rule, dict) and rule.get("id") and rule.get("name"):
                pairs.append((str(rule["id"]), str(rule["name"])))
    return pairs


def _matched_rule_ids(question: str, classification_rule_ids: tuple[str, ...]) -> list[str]:
    """Rule ids named by id or by their config name in the question."""
    lowered = question.lower()
    matched: list[str] = list(classification_rule_ids)
    for rule_id, name in _risk_rules():
        if rule_id in matched:
            continue
        # Config names carry an em dash for the divergence rules; the
        # plain-words form users type ("profit up, cash down") is the
        # part after the dash.
        urdu_name = templates.rule_label("ur", rule_id, name)
        phrases = {
            name.lower(),
            name.lower().split("—")[-1].strip(),
            urdu_name.lower(),
            urdu_name.lower().split("—")[-1].strip(),
        }
        if any(phrase and phrase in lowered for phrase in phrases):
            matched.append(rule_id)
    return matched


def _rule_answer(
    rule_ids: list[str], language: AssistantLanguage, *, roman: bool
) -> VerifiedExplanation:
    """A glossary definition per named risk rule, plus the limits note."""
    names = dict(_risk_rules())
    lines: list[str] = []
    for rule_id in rule_ids:
        lines.append(
            templates.standalone_text(language, "standalone_rule", roman=roman).format(
                name=templates.rule_label(language, rule_id, names.get(rule_id, ""), roman=roman),
                checks=templates.rule_checks(language, rule_id, roman=roman),
            )
        )
    lines.append(templates.standalone_text(language, "standalone_rule_note", roman=roman))
    return _answer("\n".join(lines), language)


def _risk_method_answer(language: AssistantLanguage, *, roman: bool) -> VerifiedExplanation:
    """How the risk checks work, naming every rule from config."""
    names = [
        templates.rule_label(language, rule_id, name, roman=roman)
        for rule_id, name in _risk_rules()
    ]
    text = templates.standalone_text(language, "standalone_risk_method", roman=roman).format(
        rules=", ".join(names)
    )
    return _answer(text, language)


def answer_standalone_question(
    question: str,
    language: AssistantLanguage,
    *,
    roman: bool = False,
) -> VerifiedExplanation:
    """Answer one no-company question deterministically, or decline honestly.

    Routing order mirrors the company path: non-stock guard first
    (greeting/system/personal/off-topic), then the scope guard
    (advice/prediction/personalised, EN/UR via M7 plus Roman Urdu),
    then methodology topics, catalogue definitions, risk-rule
    meanings, and finally company-specific intents, which get the
    honest not-available line. Anything else is unmatched — never a
    guessed answer and never an unrelated summary.
    """
    clean = question.strip()
    lowered = clean.lower()

    non_stock = query_guard.classify_non_stock_query(clean)
    if non_stock is not None:
        key = {
            "greeting": "standalone_greeting",
            "system": "standalone_system_help",
            "personal": "standalone_personal_decline",
            "off_topic": "standalone_off_topic",
        }[non_stock]
        mode: Literal["deterministic_fallback", "scope_declined"] = (
            "scope_declined" if non_stock == "personal" else "deterministic_fallback"
        )
        return _answer(templates.standalone_text(language, key, roman=roman), language, mode)

    if check_question_scope(clean) is not None or any(
        pattern.search(lowered) for pattern in _ROMAN_ADVICE_PATTERNS
    ):
        return _answer(
            templates.standalone_text(language, "standalone_decline", roman=roman),
            language,
            "scope_declined",
        )

    if "psx" in lowered or "pakistan stock exchange" in lowered:
        # No licensed PSX source is connected (licence pending): the
        # honest answer is not available, never a retrieved generic
        # filing entry or a scraped/guessed figure.
        return _answer(
            templates.standalone_text(language, "standalone_psx_not_available", roman=roman),
            language,
        )

    classification = classify_question(clean)
    catalogue = {entry.metric_id: entry for entry in list_metric_catalogue()}
    entries = [catalogue[mid] for mid in classification.metric_ids if mid in catalogue]
    rule_ids = _matched_rule_ids(clean, classification.rule_ids)

    # Names in the question resolve before any selected context
    # (P09-010): material ambiguity clarifies, a named company with
    # none selected asks for that company, never a guessed figure.
    # Altman applicability (QA-S3-07): a value/evidence/change question
    # about the Altman Z-Score with no selected company must state the
    # Financials exclusion and the insufficient-inputs abstention, never
    # a generic evidence/method answer and never a guessed sector. The
    # exclusion comes from config/metrics.yaml (MET-025 exclude_sectors:
    # Financials); sector proof for a named company needs its stored
    # record, so applicability for that company is not asserted here.
    # Definition questions keep the catalogue definition, whose wording
    # already states the same exclusion.
    if "MET-025" in classification.metric_ids and classification.intent != "definition":
        return _answer(
            templates.standalone_text(language, "standalone_altman_applicability", roman=roman),
            language,
        )
    resolution = resolve_entities(clean)
    # Definition/formula questions need no company resolution either:
    # an ambiguous ticker ("MS") must not block explaining the metric
    # (slice-3 black-box QA).
    if resolution.needs_clarification and classification.intent != "definition":
        return _answer(
            templates.standalone_text(language, "standalone_clarification", roman=roman),
            language,
        )
    # A definition/formula question is educational and needs no stored
    # company (slice-3 black-box QA), so "definition" is not gated here.
    if resolution.entities and classification.intent in (
        "metric",
        "line_item",
        "finding",
        "comparison",
        "summary",
    ):
        return _answer(
            templates.standalone_text(language, "standalone_named_company", roman=roman),
            language,
        )

    # General mechanism / product-help questions (inflation and
    # cement, why profit can fall, screener help) answer from
    # repo-owned knowledge retrieval, bound to entry evidence.
    if any(
        word in lowered
        for word in (
            "inflation",
            "mehngai",
            "مہنگائی",
            "cement",
            "screener",
            "why can profit",
            "why does profit",
            "profit fall",
            "profit decline",
            "munafa kam",
        )
    ):
        retrieved = _retrieval_answer(clean, language, roman=roman)
        if retrieved is not None:
            return retrieved

    # A definition question about a named figure or rule is answered
    # from the catalogue even when it also contains a topic word
    # ("what is peer median" still names no metric, so the peer topic
    # below answers it; "what is net margin" is a definition).
    if classification.intent == "definition" and entries:
        return _definition_answer(entries, language, roman=roman)
    if rule_ids and any(word in lowered for word in _RULE_MEANING_WORDS):
        return _rule_answer(rule_ids, language, roman=roman)

    for key, words in _TOPICS:
        if any(word in lowered for word in words):
            return _answer(templates.standalone_text(language, key, roman=roman), language)

    # Risk methodology in general ("how do risk checks work", "risk
    # checks kya hain") names no single rule and no company.
    if ("risk" in lowered or "خطرہ" in lowered or "khatra" in lowered) and any(
        word in lowered
        for word in ("check", "how", "what", "جانچ", "کیسے", "kya", "kaise", "samjhao")
    ):
        return _risk_method_answer(language, roman=roman)

    # A named figure with no definition wording asks for its value:
    # honest not-available first, catalogue definition after it.
    if entries:
        return _definition_answer(entries, language, roman=roman, needs_company_first=True)

    if classification.line_item_keys:
        item = line_item(classification.line_item_keys[0])
        if any(word in lowered for word in _RULE_MEANING_WORDS):
            text = templates.standalone_text(language, "standalone_line_item", roman=roman).format(
                name=item.label("en" if roman else language)
            )
            return _answer(text, language)
        return _answer(
            templates.standalone_text(language, "standalone_needs_company", roman=roman),
            language,
        )

    # Company-specific intents with nothing educational to add:
    # findings, comparison values, a company summary.
    if classification.intent in ("finding", "comparison", "summary", "line_item"):
        return _answer(
            templates.standalone_text(language, "standalone_needs_company", roman=roman),
            language,
        )

    retrieved = _retrieval_answer(clean, language, roman=roman)
    if retrieved is not None:
        return retrieved
    return _answer(
        templates.standalone_text(language, "standalone_unmatched", roman=roman), language
    )
