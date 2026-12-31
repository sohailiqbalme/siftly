# m8_assistant — slice-2 tests: company topics, expertise wording,
# knowledge collections with Roman bodies/provenance/withdrawal, and
# permission-filtered local concept-vector retrieval (P07/P08/P09).

from datetime import date

import pytest

from app.modules.m8_assistant.domain import templates
from app.modules.m8_assistant.domain.knowledge import (
    COLLECTION_IDS,
    load_knowledge_base,
    parse_knowledge_base,
)
from app.modules.m8_assistant.domain.retrieval import (
    RetrievalContext,
    embed_text,
    search,
    search_concept,
)
from app.modules.m8_assistant.domain.topics import detect_topic

pytestmark = pytest.mark.unit

AUTH = RetrievalContext(user_id="user-1", authenticated=True)
ANON = RetrievalContext()


@pytest.mark.parametrize(
    ("question", "topic"),
    [
        ("How much debt does the company have?", "debt"),
        ("qarz kitna hai?", "debt"),
        ("How is its cash flow?", "cash_flow"),
        ("Does it pay dividends?", "dividends"),
        ("Is the valuation high?", "valuation"),
        ("Where did these numbers come from? Show sources", "sources"),
        ("Show the source filing for that figure", "sources"),
        ("Is it profitable?", "profit"),
        ("What is the weather?", None),
    ],
)
def test_detect_topic_en_roman(question: str, topic: str | None) -> None:
    """Each whole-topic question names its own topic (P09-035)."""
    assert detect_topic(question) == topic


def test_expertise_wording_same_facts_different_depth() -> None:
    """Student gets plain meaning, analyst gets method detail (P09-041)."""
    student = templates.expertise_text("en", "student", "MET-005")
    analyst = templates.expertise_text("en", "analyst", "MET-005")
    assert student.startswith("In simple words:")
    assert "left as profit" in student
    assert analyst.startswith("Analyst detail:")
    assert student != analyst
    assert templates.expertise_text("en", "general", "MET-005") == ""
    assert templates.expertise_text("ur", "student", "MET-005", roman=True).startswith(
        "Simple words mein:"
    )


def test_collections_deepened_with_roman_and_provenance() -> None:
    """Every active collection has entries with EN/UR/Roman + source_doc."""
    base = load_knowledge_base()
    assert {c.id for c in base.collections} == set(COLLECTION_IDS)
    active = [e for e in base.entries if e.status == "active"]
    assert len(active) >= 30
    for entry in active:
        assert entry.body_en and entry.body_ur and entry.body_roman, entry.id
        assert entry.source_doc, entry.id
        assert entry.version and entry.section, entry.id
    for collection in base.collections:
        entries = [e for e in active if e.collection == collection.id]
        if collection.status == "active":
            assert len(entries) >= 3, collection.id
            assert collection.internal_use_only, collection.id
        else:
            # Blocked collections (disclosures, events) index nothing.
            assert collection.license_status == "no_licensed_source"
    indexable = base.indexable_entries(date(2026, 12, 31))
    assert all(e.collection not in ("company_disclosures", "published_events") for e in indexable)


def test_withdrawal_records_reason_and_leaves_index() -> None:
    """Withdrawal is retained with its reason, never silently deleted."""
    base = load_knowledge_base()
    withdrawn = base.withdraw("edu-margins", reason="superseded wording")
    entry = next(e for e in withdrawn.entries if e.id == "edu-margins")
    assert entry.status == "withdrawn"
    assert entry.withdrawn_reason == "superseded wording"
    assert withdrawn.index_version == base.index_version + 1
    hits = search(withdrawn, "reading margins together", AUTH, limit=5)
    assert "edu-margins" not in [hit.entry.id for hit in hits]


def test_expired_and_blocked_entries_never_indexed() -> None:
    """Validity windows and blocked collections fail closed."""
    raw = {
        "collections": [
            {
                "id": cid,
                "title": cid,
                "license_status": "repo_owned_unlicensed",
                "license_note": "internal",
                "language": ["en", "ur"],
                "jurisdiction": "general",
                "version": "1.0.0",
                "status": "blocked" if cid == "published_events" else "active",
            }
            for cid in COLLECTION_IDS
        ],
        "entries": [
            {
                "id": "old-entry",
                "collection": "education",
                "title": "Old",
                "section": "s",
                "page": None,
                "version": "0.1.0",
                "valid_from": "2020-01-01",
                "valid_until": "2020-12-31",
                "visibility": "public",
                "status": "active",
                "terms": ["margin"],
                "body_en": "Expired margin text.",
                "body_ur": "پرانا متن۔",
                "body_roman": "Purana text.",
                "source_doc": "docs/04-specs/metrics.md",
                "supersedes": None,
            }
        ],
    }
    base = parse_knowledge_base(raw)
    assert base.indexable_entries(date(2026, 12, 31)) == ()
    assert search(base, "margin", AUTH) == []


def test_concept_vector_paraphrase_and_permission_filter() -> None:
    """Concept retrieval finds paraphrases; permissions filter first."""
    base = load_knowledge_base()
    hits = search_concept(base, "borrowings burden on owners", AUTH, limit=3)
    assert hits and hits[0].entry.id == "acct-debt"
    assert hits[0].method == "concept_vector_local"
    assert "no hosted or trained model" in hits[0].method_label
    # Deterministic embedding: same text, same vector.
    assert embed_text("qarz kitna hai") == embed_text("qarz kitna hai")
    # Authenticated-only history entry is invisible anonymously in
    # every ranker, including the concept ranker.
    anon_ids = [hit.entry.id for hit in search(base, "my saved questions history", ANON, limit=5)]
    assert "product-history" not in anon_ids
    concept_anon = search_concept(base, "saved questions history", ANON, limit=5)
    assert "product-history" not in [hit.entry.id for hit in concept_anon]
    auth_hits = search(base, "my saved questions history", AUTH, limit=5)
    assert auth_hits[0].entry.id == "product-history"
    # Irrelevant questions return nothing rather than the nearest entry.
    assert search(base, "football match score", AUTH, limit=3) == []
    assert search(base, "weather forecast tomorrow", AUTH, limit=3) == []


def test_roman_urdu_knowledge_claim_binding() -> None:
    """Roman Urdu questions retrieve Roman Urdu bodies (P09-039)."""
    base = load_knowledge_base()
    hits = search(base, "mehngai cement kharchay", AUTH, limit=1)
    assert hits and hits[0].entry.id == "edu-inflation-cement"
    assert "Mehngai cement" in hits[0].entry.body("roman")
    assert "مہنگائی" in hits[0].entry.body("ur")
