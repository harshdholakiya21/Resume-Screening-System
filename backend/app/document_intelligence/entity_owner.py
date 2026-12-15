"""
Entity ownership — single canonical home per skill across categories.

Architecture:
  Ontology assigns a primary category; ownership resolver enforces one bucket
  per skill name (React → frontend, Git → tools, not duplicated everywhere).

Future: project/experience-local stacks stay on records; global skills section
  uses ownership map from document_intelligence.context hints.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Set, Tuple

from app.ai_engine.resume_intelligence.models import CategorizedSkills
from app.document_intelligence.types import OwnershipDecision
from app.utils.entity_cleanup import is_section_label_token

logger = logging.getLogger(__name__)

# Lower number = preferred category when skill appears in multiple buckets
CATEGORY_PRIORITY: Dict[str, int] = {
    "programming_languages": 1,
    "frontend": 2,
    "backend": 3,
    "databases": 4,
    "cloud": 5,
    "devops": 6,
    "ai_ml": 7,
    "cybersecurity": 8,
    "methodologies": 9,
    "engineering": 10,
    "tools": 11,
    "soft_skills": 12,
}

# Skills that should prefer tools over backend when ambiguous
_TOOLS_PREFERRED = frozenset({
    "git", "github", "jira", "docker", "kubernetes", "jenkins", "linux",
    "confluence", "postman", "figma", "slack",
})


def _category_rank(category: str, skill: str) -> int:
    skill_l = skill.lower()
    if skill_l in _TOOLS_PREFERRED and category == "tools":
        return 0
    return CATEGORY_PRIORITY.get(category, 99)


def apply_skill_ownership(
    skills: CategorizedSkills,
) -> Tuple[CategorizedSkills, List[OwnershipDecision]]:
    """
    Deduplicate skills across categories — keep highest-priority (most specific) home.
    """
    buckets: Dict[str, List[str]] = skills.to_dict()
    skill_to_cats: Dict[str, List[str]] = {}

    for category, items in buckets.items():
        if not items:
            continue
        for raw in items:
            if not raw or is_section_label_token(raw):
                continue
            key = raw.strip().lower()
            skill_to_cats.setdefault(key, []).append(category)

    decisions: List[OwnershipDecision] = []
    keep: Dict[str, Tuple[str, str]] = {}  # skill_key -> (display, category)

    for skill_key, categories in skill_to_cats.items():
        if len(categories) == 1:
            cat = categories[0]
            display = _find_display(buckets[cat], skill_key)
            keep[skill_key] = (display, cat)
            continue

        best_cat = min(
            categories,
            key=lambda c: _category_rank(c, skill_key),
        )
        display = _find_display(buckets[best_cat], skill_key)
        keep[skill_key] = (display, best_cat)
        removed = [c for c in categories if c != best_cat]
        if removed:
            decisions.append(
                OwnershipDecision(
                    skill=display,
                    kept_category=best_cat,
                    removed_from=removed,
                    reason="single_owner_priority",
                )
            )
            logger.debug(
                "Ownership: %s kept in %s (removed from %s)",
                display,
                best_cat,
                removed,
            )

    result = CategorizedSkills()
    seen_per_cat: Dict[str, Set[str]] = {k: set() for k in buckets}

    for skill_key, (display, cat) in keep.items():
        if cat not in seen_per_cat:
            continue
        if skill_key in seen_per_cat[cat]:
            continue
        seen_per_cat[cat].add(skill_key)
        current = list(getattr(result, cat, []) or [])
        current.append(display)
        setattr(result, cat, sorted(set(current), key=lambda s: (-len(s), s)))

    return result, decisions


def _find_display(items: List[str], skill_key: str) -> str:
    for item in items:
        if item.strip().lower() == skill_key:
            return item.strip()
    return skill_key.title()
