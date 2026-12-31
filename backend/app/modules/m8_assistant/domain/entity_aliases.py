"""Entity aliases and ticker disambiguation (Phase 07, P07-013).

One job: resolve a company named in a question before any selected
context is used (P09-010). An exact uppercase ticker or a full alias
resolves; a bare ambiguous word ("meta", "cat") or two different
companies named at once returns a clarification instead of a guess.
Unknown names resolve to nothing — company search, not this table,
is the route for companies outside the alias config, and PSX
entities are absent while PSX data is unlicensed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.core.config import load_domain_config


@dataclass(frozen=True)
class Entity:
    """One resolvable company: ticker, display name, typed aliases."""

    ticker: str
    name: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class EntityResolution:
    """Outcome of resolving names in one question.

    `entities` holds every distinct company the question clearly
    names (two or more means a comparison). `ambiguous` holds words
    that look like an entity but need clarification; when it is
    non-empty and no entity resolved, the caller asks, never guesses.
    """

    entities: tuple[Entity, ...] = ()
    ambiguous: tuple[str, ...] = ()

    @property
    def needs_clarification(self) -> bool:
        """True when only an ambiguous word matched."""
        return bool(self.ambiguous) and not self.entities


def load_entities() -> tuple[tuple[Entity, ...], tuple[str, ...]]:
    """Load (entities, ambiguous words) from config/entity_aliases.yaml."""
    raw = load_domain_config("entity_aliases.yaml")
    entities: list[Entity] = []
    for item in raw.get("entities", []):
        if not isinstance(item, dict):
            continue
        aliases = item.get("aliases", [])
        entities.append(
            Entity(
                ticker=str(item.get("ticker", "")).upper(),
                name=str(item.get("name", "")),
                aliases=tuple(str(alias).lower() for alias in aliases)
                if isinstance(aliases, list)
                else (),
            )
        )
    ambiguous_raw = raw.get("ambiguous_words", [])
    ambiguous = (
        tuple(str(word).lower() for word in ambiguous_raw)
        if isinstance(ambiguous_raw, list)
        else ()
    )
    return tuple(e for e in entities if e.ticker and e.name), ambiguous


def _contains_phrase(lowered: str, phrase: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", lowered) is not None


def resolve_entities(
    question: str,
    entities: tuple[Entity, ...] | None = None,
    ambiguous_words: tuple[str, ...] | None = None,
) -> EntityResolution:
    """Resolve companies named in `question`, longest alias first.

    An uppercase ticker token resolves its company. A lowercase
    ticker that is also an ordinary word (CAT, META) does not: it is
    reported ambiguous unless the full name or a clear alias is also
    present. Matched alias text is blanked so a shorter alias inside
    a longer one cannot double-count.
    """
    if entities is None or ambiguous_words is None:
        loaded_entities, loaded_ambiguous = load_entities()
        entities = loaded_entities if entities is None else entities
        ambiguous_words = loaded_ambiguous if ambiguous_words is None else ambiguous_words
    lowered = question.lower()
    remaining = lowered
    # Multi-word look-alikes ("google drive") are products, not the
    # company: blank them before alias matching so they never resolve.
    for word in ambiguous_words:
        if " " in word and _contains_phrase(remaining, word):
            remaining = re.sub(
                r"(?<!\w)" + re.escape(word) + r"(?!\w)",
                lambda match: " " * len(match.group(0)),
                remaining,
            )
    found: list[Entity] = []
    # Exact uppercase ticker tokens in the original question.
    uppercase_tokens = set(re.findall(r"\b[A-Z]{1,5}\b", question))
    for entity in entities:
        if entity.ticker in uppercase_tokens:
            found.append(entity)
    alias_pairs = sorted(
        ((alias, entity) for entity in entities for alias in entity.aliases),
        key=lambda pair: len(pair[0]),
        reverse=True,
    )
    for alias, entity in alias_pairs:
        if _contains_phrase(remaining, alias):
            if entity not in found:
                found.append(entity)
            remaining = re.sub(
                r"(?<!\w)" + re.escape(alias) + r"(?!\w)",
                lambda match: " " * len(match.group(0)),
                remaining,
            )
    ambiguous: list[str] = []
    for word in ambiguous_words:
        if _contains_phrase(remaining, word):
            # A resolved entity whose name covers the word is not
            # ambiguous ("Meta Platforms" already resolved above).
            if any(word in entity.name.lower() for entity in found):
                continue
            ambiguous.append(word)
    # A bare lowercase ticker that is an ordinary word is ambiguous.
    for entity in entities:
        ticker_lower = entity.ticker.lower()
        if (
            entity not in found
            and ticker_lower in ("cat", "meta", "ms", "gs", "v", "ma")
            and _contains_phrase(remaining, ticker_lower)
            and ticker_lower not in ambiguous
        ):
            ambiguous.append(ticker_lower)

    def _first_seen(entity: Entity) -> int:
        positions = [lowered.find(alias) for alias in entity.aliases if lowered.find(alias) >= 0]
        ticker_at = question.find(entity.ticker)
        if ticker_at >= 0:
            positions.append(ticker_at)
        return min(positions) if positions else len(lowered)

    found.sort(key=_first_seen)
    return EntityResolution(tuple(found), tuple(ambiguous))
