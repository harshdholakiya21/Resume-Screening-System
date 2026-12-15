"""
Canonical skill deduplication — highest-confidence wins, stable ordering.

Used after ontology normalization and before categorization buckets fill.
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Set

from app.ontology.types import ResolvedSkill


def dedupe_resolved_skills(
    skills: Iterable[ResolvedSkill],
    *,
    max_items: int | None = None,
) -> List[ResolvedSkill]:
    """Keep one entry per canonical_name; prefer direct over inferred, then confidence."""
    by_name: Dict[str, ResolvedSkill] = {}
    source_rank = {"direct": 3, "vocabulary": 2, "inferred": 1}

    for skill in skills:
        key = skill.canonical_name.strip().lower()
        if not key:
            continue
        existing = by_name.get(key)
        if existing is None:
            by_name[key] = skill
            continue
        new_rank = source_rank.get(skill.source, 0)
        old_rank = source_rank.get(existing.source, 0)
        if new_rank > old_rank or (
            new_rank == old_rank and skill.confidence > existing.confidence
        ):
            by_name[key] = skill

    ordered = sorted(
        by_name.values(),
        key=lambda m: (-m.confidence, -len(m.canonical_name), m.canonical_name),
    )
    if max_items is not None:
        return ordered[:max_items]
    return ordered


def merge_skill_lists(*lists: Iterable[str]) -> List[str]:
    """Case-insensitive dedupe preserving first-seen display form."""
    seen: Set[str] = set()
    out: List[str] = []
    for items in lists:
        for raw in items:
            if not raw:
                continue
            key = str(raw).strip().lower()
            if key and key not in seen:
                seen.add(key)
                out.append(str(raw).strip())
    return out
