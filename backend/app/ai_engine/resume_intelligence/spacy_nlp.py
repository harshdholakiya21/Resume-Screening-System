"""
Optional spaCy layer — enriches section boundaries and entity hints.

Falls back gracefully when model is not installed:
  python -m spacy download en_core_web_sm
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any, Optional

logger = logging.getLogger(__name__)

_NLP: Any = None
_SPACY_AVAILABLE = False


@lru_cache(maxsize=1)
def get_nlp():
    """Lazy-load spaCy pipeline; returns None if unavailable."""
    global _NLP, _SPACY_AVAILABLE
    if _NLP is not None:
        return _NLP
    try:
        import spacy

        _NLP = spacy.load("en_core_web_sm")
        _SPACY_AVAILABLE = True
        logger.info("spaCy en_core_web_sm loaded for resume intelligence")
    except Exception as exc:
        logger.warning("spaCy unavailable, using regex-only extraction: %s", exc)
        _NLP = None
        _SPACY_AVAILABLE = False
    return _NLP


def extract_org_person_hints(text: str) -> dict[str, list[str]]:
    """
    Use spaCy NER for supplementary org/person hints (not primary extraction).
    """
    nlp = get_nlp()
    if not nlp or len(text) > 100_000:
        return {"persons": [], "orgs": []}

    doc = nlp(text[:100_000])
    persons = list({ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON"})[:5]
    orgs = list({ent.text.strip() for ent in doc.ents if ent.label_ == "ORG"})[:15]
    return {"persons": persons, "orgs": orgs}


def spacy_available() -> bool:
    get_nlp()
    return _SPACY_AVAILABLE
