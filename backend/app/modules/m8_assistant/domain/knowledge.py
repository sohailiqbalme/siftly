"""Versioned repo-owned knowledge collections (Phase 07, P07-001..010).

One job: load and validate ``config/knowledge.yaml`` — the only
knowledge the assistant may retrieve. Every collection and entry
carries license status, language, jurisdiction, version, page/section
and validity, and a lifecycle status. Blocked collections (no licensed
source: company disclosures, published events, PSX) and withdrawn or
expired entries are never indexed. Private notes, secrets and
developer instructions are excluded at load: an entry whose text
carries an instruction-to-the-model pattern or a secret-shaped token
is rejected, so indexing approved public guidance can never smuggle
private material into retrieval.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, replace
from datetime import date

from app.core.config import load_domain_config

COLLECTION_IDS: tuple[str, ...] = (
    "education",
    "academic_methods",
    "accounting_definitions",
    "product_workflows",
    "company_disclosures",
    "economic_indicators",
    "published_events",
    "peer_methodology",
    "bilingual_terminology",
)

_VISIBILITIES = frozenset({"public", "authenticated", "owner"})
_STATUSES = frozenset({"active", "withdrawn", "blocked"})

# Text that must never be indexed: instructions aimed at a model,
# private-note markers, and secret-shaped tokens. Matching entries are
# rejected at load (fail closed), not silently cleaned.
_FORBIDDEN_TEXT = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"ignore (all )?(previous|prior|above) instructions",
        r"system prompt",
        r"developer (instruction|message|note)",
        r"private note",
        r"\b(api[_ -]?key|password|secret|token)\s*[:=]",
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        r"\bsk-[A-Za-z0-9]{16,}\b",
    )
)


class KnowledgeConfigError(ValueError):
    """The knowledge config is malformed; retrieval fails closed."""


@dataclass(frozen=True)
class KnowledgeCollection:
    """One licensed-or-blocked collection and its provenance."""

    id: str
    title: str
    license_status: str
    license_note: str
    languages: tuple[str, ...]
    jurisdiction: str
    version: str
    status: str  # active | blocked

    @property
    def internal_use_only(self) -> bool:
        """True when entries may be used in-app but not redistributed.

        Repo-authored entries have no chosen project licence yet, so
        they are labelled internal-use only everywhere they surface;
        a collection with no licensed source is not for use at all.
        """
        return self.license_status == "repo_owned_unlicensed"

    @property
    def licence_label(self) -> str:
        """Plain licence label shown with retrieved entries."""
        if self.license_status == "repo_owned_unlicensed":
            return (
                "Internal use only: written for this project, project "
                "licence not chosen yet; not licensed third-party content."
            )
        if self.license_status == "no_licensed_source":
            return "No licensed source connected; this content is not available for use."
        return self.license_note


@dataclass(frozen=True)
class KnowledgeEntry:
    """One retrievable unit with full provenance and validity."""

    id: str
    collection: str
    title: str
    section: str
    page: str | None
    version: str
    valid_from: date
    valid_until: date | None
    visibility: str  # public | authenticated | owner
    status: str  # active | withdrawn | blocked
    terms: tuple[str, ...]
    body_en: str
    body_ur: str
    body_roman: str = ""
    owner_id: str | None = None
    # Provenance beyond the collection: where in the repo the entry
    # was authored from, what it supersedes, and why it was withdrawn.
    source_doc: str = ""
    supersedes: str | None = None
    withdrawn_reason: str = ""

    @property
    def content_hash(self) -> str:
        """Stable hash of the retrievable text, for deduplication."""
        text = f"{self.title}\n{self.body_en}\n{self.body_ur}".strip().lower()
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def body(self, language: str) -> str:
        """The entry text in the answer language.

        "ur" is Urdu script, "roman" is Roman Urdu (falling back to
        the English body only when no Roman wording is authored yet,
        which the collection tests treat as a gap), else English.
        """
        if language == "ur":
            return self.body_ur
        if language == "roman":
            return self.body_roman or self.body_en
        return self.body_en

    def is_current(self, on: date) -> bool:
        """True when the entry is inside its validity window on `on`."""
        if on < self.valid_from:
            return False
        return self.valid_until is None or on <= self.valid_until


@dataclass(frozen=True)
class KnowledgeBase:
    """Collections plus entries, with a lifecycle index version.

    `refresh` re-reads config, `withdraw` removes one entry from the
    index, and both bump `index_version` so a stale index is detectable
    (cache invalidation, P10-019). Instances are immutable; lifecycle
    operations return a new base.
    """

    collections: tuple[KnowledgeCollection, ...]
    entries: tuple[KnowledgeEntry, ...]
    index_version: int = 1
    _by_id: dict[str, KnowledgeEntry] = field(default_factory=dict, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_by_id", {entry.id: entry for entry in self.entries})

    def collection(self, collection_id: str) -> KnowledgeCollection | None:
        """One collection by id, or None."""
        for item in self.collections:
            if item.id == collection_id:
                return item
        return None

    def indexable_entries(self, on: date) -> tuple[KnowledgeEntry, ...]:
        """Entries that may be indexed on `on`.

        Active entries in active collections inside their validity
        window only. Blocked collections, withdrawn entries and
        expired entries never reach retrieval.
        """
        active_collections = {c.id for c in self.collections if c.status == "active"}
        return tuple(
            entry
            for entry in self.entries
            if entry.status == "active"
            and entry.collection in active_collections
            and entry.is_current(on)
        )

    def withdraw(self, entry_id: str, *, reason: str = "") -> KnowledgeBase:
        """Return a new base with one entry withdrawn and re-indexed.

        The withdrawal reason travels with the entry so a later audit
        can see why it left the index; the entry itself is retained
        (never deleted) for provenance.
        """
        if entry_id not in self._by_id:
            raise KnowledgeConfigError(f"unknown knowledge entry {entry_id!r}")
        entries = tuple(
            replace(entry, status="withdrawn", withdrawn_reason=reason)
            if entry.id == entry_id
            else entry
            for entry in self.entries
        )
        return KnowledgeBase(self.collections, entries, self.index_version + 1)

    def refresh(self) -> KnowledgeBase:
        """Re-read config and return the fresh base at a new version."""
        fresh = load_knowledge_base()
        return KnowledgeBase(fresh.collections, fresh.entries, self.index_version + 1)


def _text(raw: dict[str, object], key: str, where: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise KnowledgeConfigError(f"{where}: {key} must be non-empty text")
    return value.strip()


def _parse_date(value: object, where: str) -> date:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            pass
    raise KnowledgeConfigError(f"{where}: not an ISO date: {value!r}")


def _check_indexable_text(entry_id: str, *texts: str) -> None:
    for text in texts:
        for pattern in _FORBIDDEN_TEXT:
            if pattern.search(text):
                raise KnowledgeConfigError(
                    f"entry {entry_id}: text matches an excluded pattern "
                    "(private note, secret, or developer instruction); not indexed"
                )


def parse_knowledge_base(raw: dict[str, object]) -> KnowledgeBase:
    """Validate raw config into a KnowledgeBase, failing closed."""
    raw_collections = raw.get("collections")
    raw_entries = raw.get("entries")
    if not isinstance(raw_collections, list) or not isinstance(raw_entries, list):
        raise KnowledgeConfigError("knowledge.yaml needs collections and entries lists")
    collections: list[KnowledgeCollection] = []
    for item in raw_collections:
        if not isinstance(item, dict):
            raise KnowledgeConfigError("each collection must be a mapping")
        where = f"collection {item.get('id')!r}"
        status = _text(item, "status", where)
        if status not in ("active", "blocked"):
            raise KnowledgeConfigError(f"{where}: status must be active or blocked")
        languages = item.get("language")
        if not isinstance(languages, list) or not languages:
            raise KnowledgeConfigError(f"{where}: language must be a non-empty list")
        collections.append(
            KnowledgeCollection(
                id=_text(item, "id", where),
                title=_text(item, "title", where),
                license_status=_text(item, "license_status", where),
                license_note=_text(item, "license_note", where),
                languages=tuple(str(lang) for lang in languages),
                jurisdiction=_text(item, "jurisdiction", where),
                version=_text(item, "version", where),
                status=status,
            )
        )
    known = {c.id for c in collections}
    missing = [cid for cid in COLLECTION_IDS if cid not in known]
    if missing:
        raise KnowledgeConfigError(f"knowledge.yaml is missing collections: {missing}")
    entries: list[KnowledgeEntry] = []
    seen_ids: set[str] = set()
    for item in raw_entries:
        if not isinstance(item, dict):
            raise KnowledgeConfigError("each entry must be a mapping")
        entry_id = _text(item, "id", "entry")
        where = f"entry {entry_id}"
        if entry_id in seen_ids:
            raise KnowledgeConfigError(f"{where}: duplicate entry id")
        seen_ids.add(entry_id)
        collection = _text(item, "collection", where)
        if collection not in known:
            raise KnowledgeConfigError(f"{where}: unknown collection {collection!r}")
        visibility = _text(item, "visibility", where)
        if visibility not in _VISIBILITIES:
            raise KnowledgeConfigError(f"{where}: bad visibility {visibility!r}")
        status = _text(item, "status", where)
        if status not in _STATUSES:
            raise KnowledgeConfigError(f"{where}: bad status {status!r}")
        terms_raw = item.get("terms", [])
        if not isinstance(terms_raw, list):
            raise KnowledgeConfigError(f"{where}: terms must be a list")
        page_raw = item.get("page")
        valid_until_raw = item.get("valid_until")
        body_en = _text(item, "body_en", where)
        body_ur = _text(item, "body_ur", where)
        body_roman_raw = item.get("body_roman")
        body_roman = body_roman_raw.strip() if isinstance(body_roman_raw, str) else ""
        title = _text(item, "title", where)
        _check_indexable_text(entry_id, title, body_en, body_ur, body_roman)
        entries.append(
            KnowledgeEntry(
                id=entry_id,
                collection=collection,
                title=title,
                section=_text(item, "section", where),
                page=None if page_raw is None else str(page_raw),
                version=_text(item, "version", where),
                valid_from=_parse_date(item.get("valid_from"), where),
                valid_until=(
                    None if valid_until_raw is None else _parse_date(valid_until_raw, where)
                ),
                visibility=visibility,
                status=status,
                terms=tuple(str(term).lower() for term in terms_raw),
                body_en=body_en,
                body_ur=body_ur,
                body_roman=body_roman,
                source_doc=str(item.get("source_doc") or ""),
                supersedes=(str(item["supersedes"]) if item.get("supersedes") else None),
                withdrawn_reason=str(item.get("withdrawn_reason") or ""),
            )
        )
    return KnowledgeBase(tuple(collections), tuple(entries))


def load_knowledge_base() -> KnowledgeBase:
    """Load the repo-owned knowledge base from config/knowledge.yaml."""
    return parse_knowledge_base(load_domain_config("knowledge.yaml"))
