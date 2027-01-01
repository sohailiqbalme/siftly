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
from app.modules.m8_assistant.domain import concepts as concept_catalogue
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
from app.modules.m8_assistant.domain.topics import detect_topic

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
        # Verb forms that mark Roman Urdu product-help / advice /
        # value questions ("download karoon", "bech dena",
        # "operations se kitni cash aayi").
        "karoon",
        "karun",
        "karna",
        "bech",
        "bechna",
        "khareed",
        "khareedna",
        "dena",
        "lena",
        "aayi",
        "aaya",
        "naqdi",
        "naqad",
        "karobar",
        "rozmarra",
        "mojood",
        "maujood",
        "paas",
        "andar",
        "bachi",
        "bacha",
        "farokht",
        "hissa",
        "saaf",
        "aamdani",
        "khalis",
        "majmooi",
        "chalane",
        "malikan",
        "asason",
        "grahakon",
        "udhaar",
        "khareedne",
        "saman",
        "marra",
        "roz",
        "thi",
        "tha",
        "mein",
        "batao",
        "bataein",
        "barah",
        "mahine",
        "asal",
        "banayi",
        "banaya",
        "tamam",
        "kharchay",
        "kharcha",
        "nikaal",
        "nikal",
        "godam",
        "maal",
        "se",
        "ko",
        "ka",
        "ki",
        "ke",
        "har",
        "par",
        "mila",
        "mili",
        "diya",
        "gaya",
        "gayi",
        "baqi",
        "wasooliyan",
        "zimme",
        "cheezon",
        "bechi",
        "seedhi",
        "laagat",
        "aakhri",
        "darmiyan",
        "upar",
        "neeche",
        "zyada",
        "kamaya",
        "saalon",
        "pichle",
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
    company_selected: bool = False,
) -> VerifiedExplanation:
    """A catalogue definition per named metric, from published wording.

    With `needs_company_first` the question asked for a value: the
    honest not-available line comes first and the definition follows
    as the educational part — still no company figure.
    """
    lines: list[str] = []
    evidence: list[Evidence] = []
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
        note_key = "definition_group_note" if company_selected else "standalone_definition_note"
        lines.append(
            templates.standalone_text(language, note_key, roman=roman).format(
                group=templates.group_label(language, entry.group, roman=roman),
                unit=templates.unit_label(language, entry.unit, roman=roman),
            )
        )
        record_evidence = methodology_evidence(entry.metric_id, entry.formula, entry.name)
        if record_evidence is not None:
            evidence.append(record_evidence)
            reference = record_evidence.inputs.get("verified_reference", "")
            if reference:
                lines.append(
                    templates.standalone_text(language, "definition_reference", roman=roman).format(
                        reference=reference
                    )
                )
    return _educational_answer(lines, evidence, language)


def _methodology_record(metric_id: str) -> dict[str, object] | None:
    """One formula record from the versioned methodology catalogue."""
    try:
        catalogue = load_domain_config("methodology_catalogue.yaml")
    except Exception:
        return None
    for entry in catalogue.get("formulas", []):
        if isinstance(entry, dict) and entry.get("id") == metric_id:
            record = dict(entry)
            record["_catalogue_version"] = catalogue.get("catalogue_version", "")
            record["_formula_version"] = catalogue.get("formula_version", "")
            record["_references"] = {
                str(ref.get("id")): ref
                for ref in catalogue.get("references", [])
                if isinstance(ref, dict)
            }
            return record
    return None


def _verified_reference_text(record: dict[str, object]) -> str:
    """The checked reference for a formula, in plain words.

    Only references recorded as verified in the catalogue are named
    as support, with their section/paragraph locator and stable link.
    A blocked book edition is never presented as checked support.
    """
    references = record.get("_references", {})
    parts: list[str] = []
    ref_ids = record.get("reference_ids", [])
    for ref_id in ref_ids if isinstance(ref_ids, list) else []:
        ref = references.get(str(ref_id)) if isinstance(references, dict) else None
        if not isinstance(ref, dict):
            continue
        status = str(ref.get("status", ""))
        if not status.startswith("verified"):
            continue
        title = str(ref.get("title", "")).strip()
        author = str(ref.get("author", "")).strip()
        sections = ref.get("sections") or []
        locator = ""
        if isinstance(sections, list) and sections:
            # Name the locator that supports a ratio/element definition,
            # not the whole table of contents.
            relevant = [
                str(item)
                for item in sections
                if "Ratio" in str(item) or "revenues" in str(item) or "expenses" in str(item)
            ]
            locator = ", ".join(relevant or [str(sections[0])])
        link = str(ref.get("stable_link") or "")
        text = f"{author}, {title}" if author else title
        if locator:
            text += f" ({locator})"
        if link:
            text += f" {link}"
        parts.append(text)
    return "; ".join(parts)


def _first_verified_url(record: dict[str, object]) -> str:
    """First https link inside the verified reference text, if any."""
    match = re.search(r"https://[^\s)]+", _verified_reference_text(record))
    return match.group(0).rstrip(".") if match else ""


def methodology_evidence(metric_id: str, formula: str, name: str) -> Evidence | None:
    """Concept-level evidence binding a definition to its methodology record.

    Separate from issuer observations: source is the versioned
    methodology catalogue, the locator is the formula record plus its
    verified references, and a blocked book edition/page is recorded
    as blocked — never invented.
    """
    record = _methodology_record(metric_id)
    if record is None:
        return None
    references = record.get("_references", {})
    ref_ids = record.get("reference_ids", [])
    blocked = [
        str(ref_id)
        for ref_id in (ref_ids if isinstance(ref_ids, list) else [])
        if isinstance(references, dict)
        and isinstance(references.get(str(ref_id)), dict)
        and not str(references[str(ref_id)].get("status", "")).startswith("verified")
    ]
    return Evidence(
        source=f"Methodology catalogue v{record.get('_catalogue_version', '')}",
        filing_or_field=f"{name} formula record",
        formula=formula,
        inputs={
            "concept_id": metric_id,
            "expression": str(record.get("expression", "")),
            "units": str(record.get("units", "")),
            "period_rule": str(record.get("period_rule", "")),
            "limitations": str(record.get("limitations", "")),
            # Human words only: raw catalogue codes
            # (blocked_book_edition_pages) never reach the reader.
            "reference_status": (
                "book edition and page not verified; none claimed"
                if blocked
                else "verified reference recorded"
            ),
            "verified_reference": _verified_reference_text(record),
            "book_edition_page": "not verified; none claimed" if blocked else "",
        },
        timestamp=datetime.now(UTC),
        version=str(record.get("_formula_version", "") or "1.0.0"),
        result=name,
        output_label="system_calculated",
        source_url=_first_verified_url(record),
        link_status="verified_url" if _first_verified_url(record) else "unresolved",
        link_reason=(
            ""
            if _first_verified_url(record)
            else "no verified reference link is recorded for this formula"
        ),
    )


def _concept_name(language: AssistantLanguage, concept_id: str, *, roman: bool) -> str:
    """Plain display name for one concept (never its code)."""
    catalogue = {entry.metric_id: entry for entry in list_metric_catalogue()}
    if concept_id in catalogue:
        entry = catalogue[concept_id]
        return templates.metric_label("en" if roman else language, concept_id, entry.name)
    try:
        return line_item(concept_id).label("en" if roman else language)
    except KeyError:
        return concept_id.replace("_", " ")


def _concept_basis(language: AssistantLanguage, concept_id: str, *, roman: bool) -> str:
    """What a concept is measured against, in plain words."""
    catalogue = {entry.metric_id: entry for entry in list_metric_catalogue()}
    if concept_id in catalogue:
        formula = catalogue[concept_id].formula
        denominator = formula.split("/")[-1].strip() if "/" in formula else formula
        return templates.standalone_text(language, "basis_denominator", roman=roman).format(
            denominator=denominator
        )
    try:
        return templates.standalone_text(language, f"basis_{concept_id}", roman=roman)
    except ValueError:
        return _concept_name(language, concept_id, roman=roman)


def _concept_definition_lines(
    concept_id: str, language: AssistantLanguage, *, roman: bool
) -> tuple[list[str], Evidence | None]:
    """Definition lines + methodology evidence for one concept."""
    catalogue = {entry.metric_id: entry for entry in list_metric_catalogue()}
    if concept_id in catalogue:
        entry = catalogue[concept_id]
        lines = [
            templates.standalone_text(language, "standalone_definition", roman=roman).format(
                name=_concept_name(language, concept_id, roman=roman),
                measures=templates.metric_measures(language, concept_id, roman=roman),
                formula=entry.formula,
            )
        ]
        evidence = methodology_evidence(concept_id, entry.formula, entry.name)
        if evidence is not None:
            reference = evidence.inputs.get("verified_reference", "")
            if reference:
                lines.append(
                    templates.standalone_text(language, "definition_reference", roman=roman).format(
                        reference=reference
                    )
                )
        return lines, evidence
    meaning = templates.concept_text(language, concept_id, roman=roman)
    if meaning:
        return [meaning], _line_concept_evidence(concept_id, language, roman=roman)
    return [], None


def _line_concept_evidence(
    concept_id: str, language: AssistantLanguage, *, roman: bool
) -> Evidence | None:
    """Methodology evidence for a reported-line concept definition.

    Binds the concept to the catalogue's verified accounting-element
    reference (FASB Concepts Statement No. 8, Chapter 4) and the SEC
    guide, with the concept's own id — never another metric's record.
    """
    record = _methodology_record("MET-005")
    if record is None:
        return None
    return Evidence(
        source=f"Methodology catalogue v{record.get('_catalogue_version', '')}",
        filing_or_field=f"{_concept_name(language, concept_id, roman=roman)} concept definition",
        formula="reported line definition",
        inputs={
            "concept_id": concept_id,
            "verified_reference": _verified_reference_text(record),
            "reference_status": "verified reference recorded",
        },
        timestamp=datetime.now(UTC),
        version=str(record.get("_formula_version", "") or "1.0.0"),
        result=_concept_name(language, concept_id, roman=roman),
        output_label="system_calculated",
    )


def _educational_answer(
    lines: list[str], evidence: list[Evidence], language: AssistantLanguage
) -> VerifiedExplanation:
    """One educational answer with each line bound to its evidence."""
    claims = [
        ClaimCheckResult(
            claim_text=line,
            supported=True,
            supporting_evidence_index=min(index, len(evidence) - 1) if evidence else None,
            reason="bound to methodology catalogue record",
        )
        for index, line in enumerate(lines)
    ]
    return _answer("\n".join(lines), language, claims=claims, cited_evidence=evidence)


def definition_for_concept(
    concept_id: str, language: AssistantLanguage, *, roman: bool = False
) -> VerifiedExplanation:
    """Catalogue/concept definition for one canonical concept."""
    lines, evidence = _concept_definition_lines(concept_id, language, roman=roman)
    return _educational_answer(lines, [evidence] if evidence else [], language)


def answer_educational_question(
    question: str,
    language: AssistantLanguage,
    *,
    roman: bool = False,
    carried_concepts: tuple[str, ...] = (),
    company_selected: bool = False,
) -> VerifiedExplanation | None:
    """Answer an educational kind, or None when the kind is not educational.

    Shared by the standalone and selected-company paths so routing by
    user need is identical: definitions, concept comparisons, the
    profit-versus-cash mechanism, product help and reference/language
    follow-ups never need a company and never state a company figure.
    Follow-ups resolve the carried focal concepts; with none carried
    they say so instead of answering an unrelated topic.
    """
    classification = classify_question(question)
    kind = classification.answer_kind
    concepts = list(classification.concept_ids)
    if kind == "clarification":
        return _answer(
            templates.standalone_text(language, "derived_clarification", roman=roman),
            language,
        )
    if kind == "product_help":
        lowered = question.lower()
        if any(
            word in lowered
            for word in ("spreadsheet", "excel", "xlsx", "csv", "اسپریڈشیٹ", "ایکسل")
        ):
            key = "product_help_export_spreadsheet"
        elif any(word in lowered for word in ("export", "download", "pdf", "report", "رپورٹ")):
            key = "product_help_export_pdf"
        elif any(word in lowered for word in ("compare", "peer", "موازنہ", "muqabla")):
            key = "product_help_compare"
        else:
            key = "standalone_select_help"
        return _answer(templates.standalone_text(language, key, roman=roman), language)
    if kind == "concept_explanation":
        # Polarity: "are they the same thing" takes a No lead, "can a
        # profitable business run out of cash" takes Yes.
        key = (
            "profit_cash_explanation_no"
            if concept_catalogue.profit_cash_same_thing(question)
            else "profit_cash_explanation"
        )
        lines = [templates.standalone_text(language, key, roman=roman)]
        evidence = [
            item
            for item in (
                methodology_evidence("MET-005", "Net income / Revenue", "Net margin"),
                methodology_evidence(
                    "MET-014", "reported operating cash flow", "Operating cash flow"
                ),
            )
            if item is not None
        ]
        return _educational_answer(lines, evidence, language)
    if kind == "reference_followup":
        targets = list(concepts or carried_concepts)
        if not targets:
            return _answer(
                templates.standalone_text(language, "reference_followup_missing", roman=roman),
                language,
            )
        ref_lines: list[str] = []
        ref_evidence: list[Evidence] = []
        catalogue = {entry.metric_id: entry for entry in list_metric_catalogue()}
        for concept_id in targets:
            entry = catalogue.get(concept_id)
            if entry is None:
                # Reported-line concept: its definition evidence
                # carries the verified accounting-element reference.
                line_evidence = _line_concept_evidence(concept_id, language, roman=roman)
                if line_evidence is None:
                    continue
                ref_lines.append(
                    templates.standalone_text(language, "reference_followup", roman=roman).format(
                        name=_concept_name(language, concept_id, roman=roman),
                        formula=line_evidence.formula,
                        reference=line_evidence.inputs.get("verified_reference", ""),
                    )
                )
                ref_evidence.append(line_evidence)
                continue
            record_evidence = methodology_evidence(concept_id, entry.formula, entry.name)
            reference = (
                record_evidence.inputs.get("verified_reference", "")
                if record_evidence is not None
                else ""
            )
            ref_lines.append(
                templates.standalone_text(language, "reference_followup", roman=roman).format(
                    name=_concept_name(language, concept_id, roman=roman),
                    formula=entry.formula,
                    reference=reference,
                )
            )
            if record_evidence is not None:
                ref_evidence.append(record_evidence)
        return _educational_answer(ref_lines, ref_evidence, language)
    if kind == "language_followup":
        targets = list(carried_concepts)
        if not targets:
            return _answer(
                templates.standalone_text(language, "followup_missing_topic", roman=roman),
                language,
            )
        if len(targets) >= 2:
            return _concept_comparison_answer(targets, language, roman=roman)
        def_lines, def_evidence = _concept_definition_lines(targets[0], language, roman=roman)
        return _educational_answer(def_lines, [def_evidence] if def_evidence else [], language)
    if kind == "concept_comparison":
        targets = concepts
        if len(targets) == 1 and carried_concepts:
            carried = [c for c in carried_concepts if c not in targets]
            targets = [*carried[:1], *targets] if carried else targets
        if len(targets) < 2:
            return _answer(
                templates.standalone_text(language, "followup_missing_topic", roman=roman),
                language,
            )
        return _concept_comparison_answer(targets[:2], language, roman=roman)
    if kind == "definition" and any(not c.startswith("MET-") for c in concepts):
        # Reported-line concept definitions (inventory, DPS,
        # depreciation, total assets, ...) need no company and no
        # saved metric run; metric targets in the same question keep
        # their catalogue definition beside them.
        line_def_lines: list[str] = []
        line_def_evidence: list[Evidence] = []
        for concept_id in concepts:
            concept_lines, concept_evidence = _concept_definition_lines(
                concept_id, language, roman=roman
            )
            line_def_lines.extend(concept_lines)
            if concept_evidence is not None:
                line_def_evidence.append(concept_evidence)
        if line_def_lines:
            return _educational_answer(line_def_lines, line_def_evidence, language)
    if kind == "definition" and "earnings_per_share" in concepts:
        lines, eps_evidence = _concept_definition_lines("earnings_per_share", language, roman=roman)
        return _educational_answer(lines, [eps_evidence] if eps_evidence else [], language)
    if kind == "definition" and classification.metric_ids and not classification.rule_ids:
        catalogue = {entry.metric_id: entry for entry in list_metric_catalogue()}
        entries = [catalogue[mid] for mid in classification.metric_ids if mid in catalogue]
        return _definition_answer(entries, language, roman=roman, company_selected=company_selected)
    return None


def _concept_comparison_answer(
    targets: list[str], language: AssistantLanguage, *, roman: bool
) -> VerifiedExplanation:
    """Both concepts explained, then the difference that matters."""
    lines: list[str] = []
    evidence: list[Evidence] = []
    for concept_id in targets:
        concept_lines, concept_evidence = _concept_definition_lines(
            concept_id, language, roman=roman
        )
        lines.extend(concept_lines)
        if concept_evidence is not None:
            evidence.append(concept_evidence)
    first, second = targets[0], targets[1]
    lines.append(
        templates.standalone_text(language, "concept_difference", roman=roman).format(
            first_name=_concept_name(language, first, roman=roman),
            first_basis=_concept_basis(language, first, roman=roman),
            second_name=_concept_name(language, second, roman=roman),
            second_basis=_concept_basis(language, second, roman=roman),
        )
    )
    return _educational_answer(lines, evidence, language)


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
    carried_concepts: tuple[str, ...] = (),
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
    educational = answer_educational_question(
        clean, language, roman=roman, carried_concepts=carried_concepts
    )
    if educational is not None:
        return educational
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
        gate = templates.standalone_text(language, "standalone_named_company", roman=roman)
        if classification.intent == "metric" and entries:
            # Explain the figure, then ask for the company for its value;
            # never invent the named company's figure.
            definition = _definition_answer(entries, language, roman=roman)
            return definition.model_copy(
                update={"answer_text": f"{definition.answer_text}\n{gate}"}
            )
        return _answer(gate, language)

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

    if "earnings_per_share" in classification.concept_ids:
        # No company: explain EPS and ask for a company for its value.
        lines, eps_evidence = _concept_definition_lines("earnings_per_share", language, roman=roman)
        lines.append(templates.standalone_text(language, "standalone_needs_company", roman=roman))
        return _educational_answer(lines, [eps_evidence] if eps_evidence else [], language)
    if detect_topic(clean) is not None and classification.intent == "unmatched":
        # A whole-topic company question (debt owed to lenders, ...)
        # needs a selected company; never a generic retrieved text.
        return _answer(
            templates.standalone_text(language, "standalone_needs_company", roman=roman),
            language,
        )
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
