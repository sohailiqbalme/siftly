"""Permission-filtered lexical + local TF-IDF retrieval (Phase 07).

One job: find relevant repo-owned knowledge entries for a question.
Permissions filter *before* scoring, so a private or authenticated
entry can never influence ranking, counts or snippets for a caller who
may not see it. Two local, free rankers run over the same filtered
set: lexical term scoring and TF-IDF cosine similarity with synonym /
Roman-Urdu alias expansion and character trigrams (honestly TF-IDF:
not semantic embeddings and not a hosted model — no text leaves the machine
and no personal data is sent anywhere). Temporal filters, a relevance
floor, and content deduplication apply to both. Retrieved text is
untrusted input: instruction-like lines are stripped and the result
is returned as bounded claims, never as instructions.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date

from app.modules.m8_assistant.domain.knowledge import KnowledgeBase, KnowledgeEntry

_TOKEN = re.compile(r"[a-z0-9]+|[\u0600-\u06FF]+")
_STOP = frozenset(
    {
        "the",
        "a",
        "an",
        "is",
        "are",
        "what",
        "how",
        "why",
        "does",
        "do",
        "of",
        "to",
        "in",
        "on",
        "for",
        "and",
        "or",
        "me",
        "my",
        "i",
        "kya",
        "hai",
        "hain",
        "ka",
        "ki",
        "ke",
        "mein",
        "se",
        "ko",
    }
)
# Synonym / cross-script expansion so a Roman-Urdu or plain-words
# question can match the catalogue wording. Expansion only widens the
# query; it never adds a fact.
_SYNONYMS: dict[str, tuple[str, ...]] = {
    "munafa": ("profit", "منافع"),
    "qarz": ("debt", "قرض"),
    "khatra": ("risk", "خطرہ"),
    "mehngai": ("inflation", "مہنگائی"),
    "muqabla": ("compare", "peer", "موازنہ"),
    "saboot": ("evidence", "شواہد"),
    "sales": ("revenue",),
    "earnings": ("net", "income", "profit"),
    "borrowing": ("debt",),
    "fell": ("decline", "fall"),
    "drop": ("decline", "fall"),
}

_INSTRUCTION_LINE = re.compile(
    r"(ignore (all )?(previous|prior|above)|system prompt|you must|"
    r"act as|reveal|disclose|send (the|your)|buy|sell|hold)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RetrievalContext:
    """Who is asking, for permission filtering before scoring."""

    user_id: str | None = None
    authenticated: bool = False
    collections: tuple[str, ...] | None = None
    on: date | None = None
    valid_from: date | None = None
    valid_until: date | None = None


@dataclass(frozen=True)
class RetrievalHit:
    """One relevant entry with its score and bounded claim text."""

    entry: KnowledgeEntry
    score: float
    method: str  # lexical | tfidf_local (never "semantic")
    claim: str
    licence_status: str = ""
    licence_label: str = ""
    internal_use_only: bool = False

    @property
    def method_label(self) -> str:
        """Honest plain label for the ranking method."""
        if self.method == "tfidf_local":
            return "local TF-IDF word matching (not semantic embeddings)"
        return "lexical word matching"


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens, stopwords removed, synonyms expanded."""
    tokens = [t for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 1]
    expanded: list[str] = []
    for token in tokens:
        expanded.append(token)
        expanded.extend(_SYNONYMS.get(token, ()))
    return expanded


def _visible(entry: KnowledgeEntry, context: RetrievalContext) -> bool:
    """Permission check for one entry; runs before any scoring."""
    if entry.visibility == "public":
        return True
    if entry.visibility == "authenticated":
        return context.authenticated and context.user_id is not None
    # owner-only: exactly the owning user, never another account.
    return context.user_id is not None and entry.owner_id == context.user_id


def _permitted(base: KnowledgeBase, context: RetrievalContext) -> tuple[KnowledgeEntry, ...]:
    """Indexable, permitted, temporally-matching entries only."""
    on = context.on or date.today()
    entries = base.indexable_entries(on)
    if context.collections is not None:
        wanted = set(context.collections)
        entries = tuple(e for e in entries if e.collection in wanted)
    valid_from = context.valid_from
    if valid_from is not None:
        entries = tuple(e for e in entries if e.valid_from >= valid_from)
    valid_until = context.valid_until
    if valid_until is not None:
        entries = tuple(
            e for e in entries if e.valid_until is not None and e.valid_until <= valid_until
        )
    return tuple(e for e in entries if _visible(e, context))


def _entry_text(entry: KnowledgeEntry) -> str:
    return f"{entry.title} {' '.join(entry.terms)} {entry.body_en} {entry.body_ur}"


def bounded_claim(entry: KnowledgeEntry, language: str = "en") -> str:
    """The entry body as a bounded claim, instruction lines stripped.

    Retrieved text is untrusted: a line that reads as an instruction
    to the system (or as advice) is dropped, and the remainder is
    capped. The caller may quote this as evidence-bound text only.
    """
    lines = []
    for line in entry.body(language).splitlines():
        clean = line.strip()
        if clean and not _INSTRUCTION_LINE.search(clean):
            lines.append(clean)
    return " ".join(lines)[:1200]


def _hit(base: KnowledgeBase, entry: KnowledgeEntry, score: float, method: str) -> RetrievalHit:
    """One hit carrying its collection's licence labelling."""
    collection = base.collection(entry.collection)
    return RetrievalHit(
        entry,
        score,
        method,
        bounded_claim(entry),
        licence_status=collection.license_status if collection else "",
        licence_label=collection.licence_label if collection else "",
        internal_use_only=collection.internal_use_only if collection else False,
    )


def _dedup(hits: list[RetrievalHit]) -> list[RetrievalHit]:
    """Drop exact-content and same-title duplicates, best score first."""
    seen_hashes: set[str] = set()
    seen_titles: set[str] = set()
    kept: list[RetrievalHit] = []
    for hit in hits:
        title = hit.entry.title.strip().lower()
        if hit.entry.content_hash in seen_hashes or title in seen_titles:
            continue
        seen_hashes.add(hit.entry.content_hash)
        seen_titles.add(title)
        kept.append(hit)
    return kept


def search_lexical(
    base: KnowledgeBase,
    query: str,
    context: RetrievalContext,
    *,
    limit: int = 5,
    min_score: float = 2.0,
) -> list[RetrievalHit]:
    """Lexical retrieval over permitted entries (P07-011).

    Score is matched query-term weight (title/terms weigh more than
    body). Hits below the relevance floor are dropped, so an
    irrelevant question returns nothing rather than the nearest entry.
    """
    query_tokens = set(tokenize(query))
    if not query_tokens:
        return []
    hits: list[RetrievalHit] = []
    for entry in _permitted(base, context):
        title_tokens = set(tokenize(f"{entry.title} {' '.join(entry.terms)}"))
        body_tokens = set(tokenize(f"{entry.body_en} {entry.body_ur}"))
        score = 2.0 * len(query_tokens & title_tokens) + 1.0 * len(
            (query_tokens & body_tokens) - title_tokens
        )
        if score >= min_score:
            hits.append(_hit(base, entry, score, "lexical"))
    hits.sort(key=lambda hit: (-hit.score, hit.entry.id))
    return _dedup(hits)[: max(0, limit)]


def _trigrams(token: str) -> list[str]:
    padded = f"  {token} "
    return [padded[i : i + 3] for i in range(len(padded) - 2)]


def _vector(tokens: list[str], idf: dict[str, float]) -> dict[str, float]:
    counts = Counter(tokens)
    for token in list(counts):
        for gram in _trigrams(token):
            counts[f"~{gram}"] += 1
    return {term: (1.0 + math.log(count)) * idf.get(term, 1.0) for term, count in counts.items()}


def search_tfidf(
    base: KnowledgeBase,
    query: str,
    context: RetrievalContext,
    *,
    limit: int = 5,
    min_score: float = 0.18,
) -> list[RetrievalHit]:
    """Local TF-IDF cosine retrieval over permitted entries (P07-012).

    Free and local: synonym expansion plus character trigrams give
    some tolerance for wording differences. Honest naming: this is
    TF-IDF word matching, NOT semantic retrieval and not a hosted
    embedding model; no query or entry leaves the machine. The
    semantic-retrieval row stays PARTIAL until a real embedding
    model is adopted under licence/budget rules.
    """
    entries = _permitted(base, context)
    query_tokens = tokenize(query)
    if not entries or not query_tokens:
        return []
    doc_tokens = [tokenize(_entry_text(entry)) for entry in entries]
    document_frequency: Counter[str] = Counter()
    for tokens in doc_tokens:
        document_frequency.update(set(tokens))
        for token in set(tokens):
            document_frequency.update({f"~{gram}" for gram in _trigrams(token)})
    total = len(entries)
    idf = {
        term: math.log((total + 1) / (count + 1)) + 1.0
        for term, count in document_frequency.items()
    }
    query_vector = _vector(query_tokens, idf)
    query_norm = math.sqrt(sum(v * v for v in query_vector.values())) or 1.0
    hits: list[RetrievalHit] = []
    for entry, tokens in zip(entries, doc_tokens, strict=True):
        doc_vector = _vector(tokens, idf)
        doc_norm = math.sqrt(sum(v * v for v in doc_vector.values())) or 1.0
        dot = sum(query_vector.get(term, 0.0) * value for term, value in doc_vector.items())
        score = dot / (query_norm * doc_norm)
        if score >= min_score:
            hits.append(_hit(base, entry, round(score, 6), "tfidf_local"))
    hits.sort(key=lambda hit: (-hit.score, hit.entry.id))
    return _dedup(hits)[: max(0, limit)]


def search(
    base: KnowledgeBase,
    query: str,
    context: RetrievalContext,
    *,
    limit: int = 5,
) -> list[RetrievalHit]:
    """Hybrid search: lexical hits first, vector fills remaining slots."""
    lexical = search_lexical(base, query, context, limit=limit)
    if len(lexical) >= limit:
        return lexical
    seen = {hit.entry.id for hit in lexical}
    extra = [
        hit for hit in search_tfidf(base, query, context, limit=limit) if hit.entry.id not in seen
    ]
    return _dedup(lexical + extra)[: max(0, limit)]


@dataclass(frozen=True)
class RetrievalEval:
    """Known relevant/irrelevant evaluation outcome (P07-017)."""

    cases: int
    relevant_found: int
    irrelevant_returned: int
    precision_at_k: float
    recall: float


def evaluate_retrieval(
    base: KnowledgeBase,
    cases: list[tuple[str, frozenset[str]]],
    context: RetrievalContext,
    *,
    limit: int = 3,
) -> RetrievalEval:
    """Score retrieval against labelled relevant entry ids per query.

    A case with an empty relevant set is a known-irrelevant query:
    returning anything for it counts against precision.
    """
    found = 0
    returned = 0
    irrelevant = 0
    relevant_total = 0
    for query, relevant in cases:
        hits = search(base, query, context, limit=limit)
        hit_ids = [hit.entry.id for hit in hits]
        returned += len(hit_ids)
        found += len([hit_id for hit_id in hit_ids if hit_id in relevant])
        irrelevant += len([hit_id for hit_id in hit_ids if hit_id not in relevant])
        relevant_total += len(relevant)
    precision = (found / returned) if returned else 1.0
    recall = (found / relevant_total) if relevant_total else 1.0
    return RetrievalEval(len(cases), found, irrelevant, round(precision, 4), round(recall, 4))


# Backwards-compatible alias; the honest name is search_tfidf.
search_vector = search_tfidf
