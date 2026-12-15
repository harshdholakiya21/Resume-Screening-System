"""
Ontology-aware implied skill inference and domain categorization.

Examples:
  Next.js -> React, JavaScript
  FastAPI -> Python
  Spring Boot -> Java
"""

from __future__ import annotations

import logging
from typing import Callable, Dict, List, Optional, Set, Tuple

from app.ontology.cache import OntologyCache
from app.ontology.types import OntologySkillRecord, ResolvedSkill

logger = logging.getLogger(__name__)

# MIND technicalDomains -> recruiter CategorizedSkills buckets
DOMAIN_TO_CATEGORY: Dict[str, str] = {
    "Frontend": "frontend",
    "Backend": "backend",
    "DevOps": "devops",
    "Cybersecurity": "cybersecurity",
    "AI/ML": "ai_ml",
    "Data Engineering": "ai_ml",
    "Data Science": "ai_ml",
    "Cloud": "cloud",
    "Networking": "tools",
    "Embedded Systems": "engineering",
    "Mobile": "frontend",
    "Database": "databases",
    "Databases": "databases",
    "Testing": "tools",
    "Game Development": "tools",
    "Engineering": "engineering",
    "Mechanical": "engineering",
    "Aerospace": "engineering",
    "Simulation": "engineering",
    "Design": "engineering",
}

# Skill types from ontology -> category hints
TYPE_TO_CATEGORY: Dict[str, str] = {
    "Programming Language": "programming_languages",
    "Language": "programming_languages",
    "Framework": "backend",
    "Library": "backend",
    "Database": "databases",
    "Tool": "tools",
    "Service": "cloud",
    "Platform": "cloud",
    "Protocol": "tools",
    "Methodology": "methodologies",
}


# Per-domain: categories that should NEVER be produced by inference.
# Aerospace/mechanical resumes should not see frontend/mobile ecosystems
# hallucinated from a single weak Vue.js or React match.
_DOMAIN_INFER_SUPPRESS: Dict[str, Set[str]] = {
    "aerospace":   {"frontend", "mobile"},
    "mechanical":  {"frontend", "mobile"},
    "electrical":  {"frontend", "mobile"},
    "finance":     {"frontend", "mobile", "engineering"},
    "healthcare":  {"frontend", "mobile", "engineering"},
}

# For non-software domains: depth-1 only + raised min confidence.
# This prevents transitive chains like Vue.js → Vuex → Vue Router → Element UI.
_NON_SOFTWARE_MAX_DEPTH = 1
_NON_SOFTWARE_MIN_CONFIDENCE = 0.88


class OntologyInferencer:
    """Expand direct matches with implied skills and assign recruiter categories."""

    def __init__(self, cache: OntologyCache, max_depth: int = 2) -> None:
        self._cache = cache
        self._max_depth = max_depth

    def infer_implied(
        self,
        direct: List[ResolvedSkill],
        *,
        min_confidence: float = 0.78,
        domain_hint: Optional[object] = None,
    ) -> Tuple[List[ResolvedSkill], List[str]]:
        """
        BFS implied skill expansion from impliesKnowingSkills edges.

        Domain-aware suppression:
          - Non-software resumes (aerospace, mechanical, …) get depth-1 only
            and a raised min_confidence (0.88) to prevent transitive chains.
          - Categories in _DOMAIN_INFER_SUPPRESS for the resume domain are
            blocked entirely — stops frontend ecosystem hallucination on
            aerospace resumes when Vue.js or React appears as a weak match.

        Returns (inferred_skills, suppressed_names).
        """
        if not self._cache.is_loaded:
            return []

        primary = getattr(domain_hint, "primary", "general") if domain_hint else "general"
        is_software = primary in ("software", "general")

        # Stricter caps for non-software domains
        effective_max_depth = self._max_depth if is_software else _NON_SOFTWARE_MAX_DEPTH
        effective_min_conf = min_confidence if is_software else max(
            min_confidence, _NON_SOFTWARE_MIN_CONFIDENCE
        )
        suppress_cats = _DOMAIN_INFER_SUPPRESS.get(primary, set())

        known: Set[str] = {m.canonical_name for m in direct}
        inferred: List[ResolvedSkill] = []
        suppressed: List[str] = []
        queue: List[tuple[str, str, int]] = []  # (canonical, parent, depth)

        for match in direct:
            record = self._cache.get_by_canonical(match.canonical_name)
            if not record:
                continue
            for implied_name in record.implied_skills:
                if implied_name not in known:
                    queue.append((implied_name, match.canonical_name, 1))

        while queue:
            name, parent, depth = queue.pop(0)
            if name in known or depth > effective_max_depth:
                continue

            record = self._cache.get_by_canonical(name)
            if not record:
                continue

            known.add(name)
            inferred_cat = self.categorize_record(record)

            # Domain suppression: block entire categories from being inferred
            if inferred_cat in suppress_cats:
                suppressed.append(name)
                logger.debug(
                    "Inference suppressed: %s (category=%s, domain=%s, parent=%s)",
                    name, inferred_cat, primary, parent,
                )
                continue

            # Confidence decay — inferred skills must not inflate recruiter counts
            confidence = max(effective_min_conf, 0.88 - depth * 0.14)
            entry = ResolvedSkill(
                canonical_name=record.name,
                matched_alias=name,
                confidence=confidence,
                source="inferred",
                skill_types=list(record.skill_types),
                technical_domains=list(record.technical_domains),
                implied_from=parent,
            )
            entry.category = inferred_cat
            if confidence >= effective_min_conf:
                inferred.append(entry)
            logger.debug("Inferred skill: %s (from %s, depth=%d)", name, parent, depth)

            if depth < effective_max_depth:
                for child in record.implied_skills:
                    if child not in known:
                        queue.append((child, name, depth + 1))

        if suppressed:
            logger.info(
                "Inference suppressed %d skills for domain=%s: %s",
                len(suppressed), primary, suppressed[:10],
            )

        return inferred, suppressed

    def categorize_record(self, record: OntologySkillRecord) -> str:
        """Map ontology metadata to recruiter skill bucket."""
        for domain in record.technical_domains:
            cat = DOMAIN_TO_CATEGORY.get(domain)
            if cat:
                return cat

        for stype in record.skill_types:
            cat = TYPE_TO_CATEGORY.get(stype)
            if cat:
                return cat

        if record.supported_languages and not record.technical_domains:
            return "programming_languages"

        return "tools"

    def categorize_resolved(
        self,
        skills: List[ResolvedSkill],
        domain_hint: Optional[object] = None,
        allow_category_fn: Optional[Callable[..., bool]] = None,
    ) -> Dict[str, List[str]]:
        """Group canonical names into CategorizedSkills dict keys."""
        buckets: Dict[str, Set[str]] = {
            "programming_languages": set(),
            "frontend": set(),
            "backend": set(),
            "databases": set(),
            "cloud": set(),
            "devops": set(),
            "ai_ml": set(),
            "tools": set(),
            "cybersecurity": set(),
            "methodologies": set(),
            "engineering": set(),
            "soft_skills": set(),
        }

        for skill in skills:
            record = self._cache.get_by_canonical(skill.canonical_name)
            if record:
                cat = skill.category or self.categorize_record(record)
                tech_domains = list(record.technical_domains)
            else:
                cat = skill.category or "tools"
                tech_domains = []

            if allow_category_fn and domain_hint is not None:
                if not allow_category_fn(
                    domain_hint,
                    cat,
                    skill.confidence,
                    tech_domains,
                ):
                    reassigned = False
                    for fallback in ("engineering", "tools", "methodologies", "programming_languages"):
                        if fallback != cat and allow_category_fn(
                            domain_hint, fallback, skill.confidence, tech_domains
                        ):
                            cat = fallback
                            reassigned = True
                            break
                    if not reassigned:
                        logger.debug(
                            "Domain filter skipped %s (was %s, domain=%s)",
                            skill.canonical_name,
                            cat,
                            getattr(domain_hint, "primary", "?"),
                        )
                        continue

            if cat not in buckets:
                cat = "tools"
            buckets[cat].add(skill.canonical_name)
            skill.category = cat

        result = {k: sorted(v, key=lambda s: (-len(s), s)) for k, v in buckets.items()}

        # Enforce single canonical ownership: if the same skill name appears
        # in multiple buckets (can happen when direct + inferred paths disagree),
        # keep only the highest-priority bucket assignment.
        # Priority order (higher index = higher priority):
        _BUCKET_PRIORITY = {
            "programming_languages": 8,
            "engineering": 7,
            "databases": 6,
            "backend": 5,
            "frontend": 4,
            "cloud": 4,
            "devops": 3,
            "ai_ml": 3,
            "cybersecurity": 3,
            "tools": 2,
            "methodologies": 1,
            "soft_skills": 0,
        }
        all_owned: Dict[str, str] = {}  # canonical_lower → owning bucket
        for bucket, skill_list in result.items():
            for s in skill_list:
                key = s.strip().lower()
                existing_bucket = all_owned.get(key)
                if existing_bucket is None:
                    all_owned[key] = bucket
                elif _BUCKET_PRIORITY.get(bucket, 0) > _BUCKET_PRIORITY.get(existing_bucket, 0):
                    all_owned[key] = bucket

        # Remove duplicates from non-owning buckets
        for bucket in result:
            result[bucket] = [
                s for s in result[bucket]
                if all_owned.get(s.strip().lower()) == bucket
            ]

        return result

    def assign_confidence(self, direct: List[ResolvedSkill], inferred: List[ResolvedSkill]) -> float:
        """Aggregate ontology confidence for extraction_meta."""
        if not direct and not inferred:
            return 0.0
        scores = [m.confidence for m in direct] + [m.confidence for m in inferred]
        return sum(scores) / len(scores)
