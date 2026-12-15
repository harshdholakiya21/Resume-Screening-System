"""
Recruiter-grade quality layer — thresholds, deduplication, and audit helpers.

Architecture (pre-embeddings):
  preprocess → ontology normalize (confidence gates) → post_process → API audit

Future: vector search plugs in at matching.SkillResolver without changing these gates.
"""

from app.quality.thresholds import QualityThresholds, get_quality_thresholds
from app.quality.skill_dedup import dedupe_resolved_skills, merge_skill_lists

__all__ = [
    "QualityThresholds",
    "get_quality_thresholds",
    "dedupe_resolved_skills",
    "merge_skill_lists",
]
