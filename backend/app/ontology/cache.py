"""
In-memory ontology cache — O(1) alias resolution and n-gram text scanning.

Architecture: load once at startup, serve all resume extractions without
re-parsing JSON. Future vector indexes can attach to the same canonical index.
"""

from __future__ import annotations

import logging
import re
from typing import Dict, List, Optional, Set, Tuple

from app.ontology.types import OntologyConceptRecord, OntologySkillRecord

logger = logging.getLogger(__name__)

# Normalize lookup keys: lowercase, collapse whitespace, strip punctuation edges
_KEY_RE = re.compile(r"[\s]+")
_PUNCT_STRIP = re.compile(r"^[\s.,;|•·\-–—]+|[\s.,;|•·\-–—]+$")


def normalize_lookup_key(text: str) -> str:
    """Stable key for alias dictionary (not canonical display name)."""
    key = _KEY_RE.sub(" ", str(text).strip().lower())
    return _PUNCT_STRIP.sub("", key)


def _alias_variants(alias: str) -> Set[str]:
    """Generate lookup variants (react.js -> reactjs style)."""
    base = normalize_lookup_key(alias)
    variants = {base}
    compact = base.replace(".", "").replace("-", "").replace("_", " ").replace("  ", " ")
    variants.add(compact)
    variants.add(compact.replace(" ", ""))
    return {v for v in variants if v and len(v) >= 1}


class OntologyCache:
    """
    Runtime lookup store built from MIND aggregated skills + concepts.

    - alias_index: normalized alias -> canonical skill record
    - canonical_index: canonical name -> record
    - concept_index: concept name/alias -> concept record
    """

    VERSION = "mind_1.0"

    def __init__(self) -> None:
        self.alias_index: Dict[str, OntologySkillRecord] = {}
        self.canonical_index: Dict[str, OntologySkillRecord] = {}
        self.concept_index: Dict[str, OntologyConceptRecord] = {}
        self._aliases_by_length: List[Tuple[str, str]] = []
        self._loaded = False
        self.skill_count = 0
        self.alias_count = 0

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def build(
        self,
        skills: List[OntologySkillRecord],
        concepts: List[OntologyConceptRecord],
    ) -> None:
        """Populate indexes from parsed ontology records."""
        self.alias_index.clear()
        self.canonical_index.clear()
        self.concept_index.clear()

        for record in skills:
            self.canonical_index[record.name] = record
            for alias in (record.name, *record.synonyms):
                for variant in _alias_variants(alias):
                    existing = self.alias_index.get(variant)
                    if existing and existing.name != record.name:
                        # Prefer longer canonical name on collision (heuristic)
                        if len(record.name) >= len(existing.name):
                            self.alias_index[variant] = record
                    else:
                        self.alias_index[variant] = record

        for concept in concepts:
            for alias in (concept.name, *concept.synonyms):
                key = normalize_lookup_key(alias)
                if key:
                    self.concept_index[key] = concept

        self._aliases_by_length = sorted(
            self.alias_index.keys(),
            key=lambda k: (-len(k), k),
        )
        self.skill_count = len(skills)
        self.alias_count = len(self.alias_index)
        self._loaded = True
        logger.info(
            "Ontology cache ready: %d skills, %d aliases, %d concepts",
            self.skill_count,
            self.alias_count,
            len(concepts),
        )

    def get_by_canonical(self, name: str) -> Optional[OntologySkillRecord]:
        return self.canonical_index.get(name)

    def resolve_alias(self, token: str) -> Optional[OntologySkillRecord]:
        """Resolve raw token to ontology skill via alias index."""
        if not token or not self._loaded:
            return None
        for variant in _alias_variants(token):
            hit = self.alias_index.get(variant)
            if hit:
                return hit
        return None

    def scan_ngrams(self, text: str, max_n: int = 5) -> List[Tuple[OntologySkillRecord, str]]:
        """
        Extract ontology skills via word n-grams (fast for large alias sets).

        Returns list of (record, matched_phrase) without duplicates by canonical name.
        """
        if not self._loaded or not text:
            return []

        tokens = re.findall(r"[a-zA-Z0-9#+./\-]+", text.lower())
        if not tokens:
            return []

        seen: Set[str] = set()
        hits: List[Tuple[OntologySkillRecord, str]] = []

        for i in range(len(tokens)):
            for n in range(min(max_n, len(tokens) - i), 0, -1):
                phrase = " ".join(tokens[i : i + n])
                record = self.alias_index.get(phrase)
                if not record:
                    compact = phrase.replace(" ", "")
                    record = self.alias_index.get(compact)
                if record and record.name not in seen:
                    seen.add(record.name)
                    hits.append((record, phrase))
                    break  # longest match at position i

        return hits

    def scan_phrases_sorted(self, text: str, limit: int = 400) -> List[Tuple[OntologySkillRecord, str]]:
        """
        Longest-alias-first boundary scan — supplements n-grams for multi-word skills.
        Capped to avoid pathological runtime on huge resumes.
        """
        if not self._loaded or not text:
            return []

        lower = text.lower()
        seen: Set[str] = set()
        hits: List[Tuple[OntologySkillRecord, str]] = []

        for alias in self._aliases_by_length:
            if len(alias) < 2:
                continue
            if alias not in lower:
                continue
            try:
                pat = re.compile(rf"(?<!\w){re.escape(alias)}(?!\w)", re.I)
            except re.error:
                continue
            if pat.search(lower):
                record = self.alias_index[alias]
                if record.name not in seen:
                    seen.add(record.name)
                    hits.append((record, alias))
                    if len(hits) >= limit:
                        break
        return hits
