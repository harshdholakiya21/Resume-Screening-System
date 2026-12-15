"""
Canonical skill normalization via MIND ontology alias resolution.

Examples (ontology-driven, not hardcoded):
  reactjs / react.js -> React
  postgres sql -> PostgreSQL
  nodejs -> Node.js
"""

from __future__ import annotations

import logging
import re
from typing import List, Optional, Tuple

# Import noise filters only — avoid app.ai_engine package __init__ circular imports
from app.ai_engine.resume_intelligence import normalization as _norm
from app.ontology.cache import OntologyCache, normalize_lookup_key
from app.ontology.types import OntologySkillRecord, ResolvedSkill
from app.quality.thresholds import get_quality_thresholds
from app.utils.entity_cleanup import is_low_quality_token, is_section_label_token

logger = logging.getLogger(__name__)

# High-frequency resume variants not always in MIND synonyms
_PRE_ONTOLOGY_ALIASES = {
    "postgres sql": "postgresql",
    "postgre sql": "postgresql",
    "postgress": "postgresql",
    "postgres": "postgresql",
    "react.js": "react",
    "reactjs": "react",
    "nodejs": "node.js",
    "node": "node.js",
    "amazon web services": "aws",
    "google cloud platform": "google cloud",
}

# Delimiters common in resume skills sections
_SKILL_SPLIT_RE = re.compile(r"[,;|•·/\n]+")


class OntologyNormalizer:
    """Maps noisy raw tokens to canonical MIND skill names."""

    def __init__(self, cache: OntologyCache) -> None:
        self._cache = cache

    def normalize_token(
        self,
        raw: str,
        candidate_name: Optional[str] = None,
    ) -> Tuple[Optional[ResolvedSkill], Optional[str]]:
        """
        Normalize a single candidate token.

        Returns (ResolvedSkill, rejection_reason). rejection_reason set if rejected.
        """
        if not raw or not str(raw).strip():
            return None, "empty"

        token = str(raw).strip()
        if is_section_label_token(token) or is_low_quality_token(token):
            return None, "section_or_noise"

        # Apply legacy alias map before ontology lookup (postgres -> postgresql, etc.)
        lowered = token.lower()
        if lowered in _PRE_ONTOLOGY_ALIASES:
            token = _PRE_ONTOLOGY_ALIASES[lowered]
        pre = _norm.normalize_skill(token)
        if not pre:
            return None, "noise_filter"

        if _norm.reject_name_as_skill(pre, candidate_name):
            return None, "candidate_name"

        record = self._cache.resolve_alias(token) or self._cache.resolve_alias(pre)
        if not record:
            # Fallback: title-case unknown but valid tokens (legacy vocab skills)
            thresholds = get_quality_thresholds()
            display = _title_case_skill(pre)
            return ResolvedSkill(
                canonical_name=display,
                matched_alias=token,
                confidence=thresholds.ontology_vocabulary_min,
                source="vocabulary",
                skill_types=[],
                technical_domains=[],
            ), None

        if record.name.lower() != normalize_lookup_key(token) and normalize_lookup_key(token) != pre:
            logger.debug(
                "Ontology normalization: %r -> %s (via %s)",
                token,
                record.name,
                pre,
            )

        confidence = _match_confidence(token, record)
        thresholds = get_quality_thresholds()
        if confidence < thresholds.ontology_direct_min:
            return None, "below_confidence_threshold"
        return ResolvedSkill(
            canonical_name=record.name,
            matched_alias=token,
            confidence=confidence,
            source="direct",
            skill_types=list(record.skill_types),
            technical_domains=list(record.technical_domains),
        ), None

    def extract_section_candidates(self, skills_section: str) -> List[str]:
        """Split skills section into lookup candidates (longest phrases first)."""
        if not skills_section:
            return []
        candidates: List[str] = []
        for part in _SKILL_SPLIT_RE.split(skills_section):
            chunk = part.strip(" .-–—•")
            if not chunk or len(chunk) < 2:
                continue
            candidates.append(chunk)
            # Sub-split parenthetical lists: "Python (Django, FastAPI)"
            inner = re.sub(r"[\(\)]", ",", chunk)
            for sub in _SKILL_SPLIT_RE.split(inner):
                sub = sub.strip()
                if sub and sub != chunk:
                    candidates.append(sub)
        return candidates

    def normalize_batch(
        self,
        tokens: List[str],
        candidate_name: Optional[str] = None,
    ) -> Tuple[List[ResolvedSkill], List[str], List[str]]:
        """
        Normalize many tokens; returns (resolved, rejected, normalization_log).
        """
        resolved: List[ResolvedSkill] = []
        rejected: List[str] = []
        log: List[str] = []
        seen: set[str] = set()

        thresholds = get_quality_thresholds()
        for token in tokens:
            match, reason = self.normalize_token(token, candidate_name)
            if reason:
                rejected.append(token)
                continue
            if match and match.confidence < thresholds.ontology_direct_min:
                if match.source == "vocabulary" and match.confidence < thresholds.ontology_vocabulary_min:
                    rejected.append(token)
                    continue
                if match.source != "vocabulary":
                    rejected.append(token)
                    continue
            if match and match.canonical_name not in seen:
                seen.add(match.canonical_name)
                resolved.append(match)
                if match.source == "direct" and match.matched_alias.lower() != match.canonical_name.lower():
                    log.append(f"{match.matched_alias} -> {match.canonical_name}")

        return resolved, rejected, log


def _match_confidence(token: str, record: OntologySkillRecord) -> float:
    """Higher confidence for exact canonical or synonym hits."""
    key = normalize_lookup_key(token)
    if key == normalize_lookup_key(record.name):
        return 0.98
    for syn in record.synonyms:
        if key == normalize_lookup_key(syn):
            return 0.95
    return 0.88


def _title_case_skill(pre: str) -> str:
    """Display form for valid tokens not in ontology (e.g. niche engineering tools)."""
    special = {
        "c#": "C#",
        "c++": "C++",
        "node.js": "Node.js",
        "ci/cd": "CI/CD",
        "api": "API",
        "sql": "SQL",
        "aws": "AWS",
        "nlp": "NLP",
    }
    if pre in special:
        return special[pre]
    if "." in pre or "+" in pre or "#" in pre:
        return pre.upper() if len(pre) <= 4 else pre.title()
    return pre.title()
