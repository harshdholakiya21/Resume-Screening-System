"""
Embedding service stub — future vector search integration point.

When enabled (Settings.embedding_model + API key):
  - encode job requirements and candidate skill phrases
  - replace substring overlap in ScoringEngine with cosine similarity

Current production path uses ontology canonical resolution only.
"""

from __future__ import annotations

import logging
from typing import List, Optional

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Pluggable semantic similarity backend.

    Not wired in production yet — SemanticMatcher and SkillResolver keep
    stable contracts so enabling embeddings does not change API shapes.
    """

    def __init__(self, model: str = "text-embedding-3-small") -> None:
        self.model = model
        self._enabled = False

    @property
    def enabled(self) -> bool:
        return self._enabled

    def encode(self, texts: List[str]) -> Optional[List[List[float]]]:
        """Return embedding vectors when provider is configured."""
        if not self._enabled or not texts:
            return None
        logger.debug("EmbeddingService.encode called (stub) n=%d", len(texts))
        return None

    def cosine_similarity(self, a: List[float], b: List[float]) -> float:
        if not a or not b or len(a) != len(b):
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))
        na = sum(x * x for x in a) ** 0.5
        nb = sum(y * y for y in b) ** 0.5
        if na == 0 or nb == 0:
            return 0.0
        return dot / (na * nb)
