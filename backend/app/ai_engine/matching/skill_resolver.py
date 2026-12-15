"""
Ontology-aware skill resolution for job ↔ resume matching.

Normalizes job required/preferred skills and resume tokens to canonical
MIND names so "reactjs" matches "React" in job postings.
"""

from __future__ import annotations

import logging
from typing import List, Optional, Set, Tuple

from app.ontology.cache import normalize_lookup_key
from app.ontology.service import is_ontology_ready
from app.ontology.normalizer import OntologyNormalizer
from app.ontology.service import get_ontology_cache

logger = logging.getLogger(__name__)


class SkillResolver:
    """Resolve raw skill strings to canonical ontology names."""

    def __init__(self) -> None:
        self._normalizer: Optional[OntologyNormalizer] = None
        if is_ontology_ready():
            self._normalizer = OntologyNormalizer(get_ontology_cache())

    def resolve(self, raw: str) -> Tuple[str, float]:
        """
        Returns (canonical_or_display_name, confidence).
        Falls back to title-cased token when ontology unavailable.
        """
        if not raw or not str(raw).strip():
            return "", 0.0

        if self._normalizer:
            match, reason = self._normalizer.normalize_token(raw)
            if match and not reason:
                return match.canonical_name, match.confidence

        # Fallback: normalized lowercase display
        key = normalize_lookup_key(raw)
        return key.title() if key else raw.strip(), 0.55

    def resolve_list(self, skills: List[str]) -> List[Tuple[str, float]]:
        seen: Set[str] = set()
        out: List[Tuple[str, float]] = []
        for s in skills:
            name, conf = self.resolve(s)
            if not name:
                continue
            lk = name.lower()
            if lk not in seen:
                seen.add(lk)
                out.append((name, conf))
        return out

    def canonical_set(self, skills: List[str]) -> Set[str]:
        return {name.lower() for name, _ in self.resolve_list(skills)}

    def match_skill(
        self,
        job_skill: str,
        candidate_skills: Set[str],
        inferred_skills: Set[str],
    ) -> Tuple[bool, bool, str]:
        """
        Check if job skill matches candidate.

        Returns (matched_direct, matched_inferred, canonical_job_skill).
        """
        canonical, _ = self.resolve(job_skill)
        if not canonical:
            return False, False, job_skill
        key = canonical.lower()
        direct = key in candidate_skills
        inferred = key in inferred_skills
        # Substring fallback for compound labels
        if not direct and not inferred:
            direct = any(key in c or c in key for c in candidate_skills)
            inferred = any(key in c or c in key for c in inferred_skills)
        return direct, inferred, canonical
