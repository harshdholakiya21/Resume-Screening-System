"""
Semantic matching foundation — ontology-aware resume ↔ job intelligence.

Modules:
  semantic_matcher   — main match orchestration
  scoring_engine     — weighted recruiter scores
  gap_analyzer       — skill / cert / experience gaps
  recommendation_engine — actionable recruiter recommendations
  skill_resolver     — MIND canonical skill resolution
  domain_profiles    — multi-industry weight profiles
  domain_routing     — domain-first gating, taxonomy, role classification (embedding-ready)
"""

from app.ai_engine.matching.semantic_matcher import SemanticMatcher
from app.ai_engine.matching.types import CandidateProfile, JobRequirements, MatchReport

__all__ = [
    "SemanticMatcher",
    "CandidateProfile",
    "JobRequirements",
    "MatchReport",
]
