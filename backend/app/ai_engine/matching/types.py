"""
Semantic matching types — recruiter reports and candidate profiles.

Structured for future vector embeddings: each field maps cleanly to
embedding indexes without API shape changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class JobRequirements:
    """Normalized job requirements for scoring."""

    job_id: Optional[int] = None
    title: str = ""
    required_skills: List[str] = field(default_factory=list)
    preferred_skills: List[str] = field(default_factory=list)
    domains: List[str] = field(default_factory=list)
    min_experience_years: Optional[float] = None
    education_keywords: List[str] = field(default_factory=list)
    certification_keywords: List[str] = field(default_factory=list)
    domain_profile: str = "software"  # software | mechanical | aerospace | ...
    role_family: str = "general"
    primary_domain: str = "software"
    employment_type: Optional[str] = None
    location: Optional[str] = None


@dataclass
class CandidateProfile:
    """Resume intelligence condensed for matching."""

    resume_id: Optional[int] = None
    candidate_name: Optional[str] = None
    canonical_skills: List[str] = field(default_factory=list)
    inferred_skills: List[str] = field(default_factory=list)
    all_skills: List[str] = field(default_factory=list)
    domains: List[str] = field(default_factory=list)
    experience_years: Optional[float] = None
    education_titles: List[str] = field(default_factory=list)
    certifications: List[str] = field(default_factory=list)
    project_technologies: List[str] = field(default_factory=list)
    experience_titles: List[str] = field(default_factory=list)
    experience_technologies: List[str] = field(default_factory=list)
    soft_skills: List[str] = field(default_factory=list)
    headline: Optional[str] = None
    summary: Optional[str] = None
    ontology_confidence: float = 0.0
    # Domain-first routing (populated by candidate_profile_builder)
    domain_context: Optional[Dict[str, Any]] = None
    primary_domain_family: str = "general"
    domain_confidence: float = 0.0


@dataclass
class MatchReport:
    """Recruiter-style semantic match output."""

    overall_score: float = 0.0
    matched_skills: List[str] = field(default_factory=list)
    missing_skills: List[str] = field(default_factory=list)
    preferred_matched: List[str] = field(default_factory=list)
    inferred_strengths: List[str] = field(default_factory=list)
    domain_alignment: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    score_breakdown: Dict[str, float] = field(default_factory=dict)
    score_components: Dict[str, float] = field(default_factory=dict)
    required_direct_count: int = 0
    required_inferred_count: int = 0
    gap_analysis: Dict[str, Any] = field(default_factory=dict)
    confidence_explanations: List[str] = field(default_factory=list)
    passes_threshold: bool = False
    domain_routing: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall_score": round(self.overall_score, 2),
            "matched_skills": self.matched_skills,
            "missing_skills": self.missing_skills,
            "preferred_matched": self.preferred_matched,
            "inferred_strengths": self.inferred_strengths,
            "domain_alignment": self.domain_alignment,
            "recommendations": self.recommendations,
            "score_breakdown": self.score_breakdown,
            "score_components": self.score_components,
            "gap_analysis": self.gap_analysis,
            "confidence_explanations": self.confidence_explanations,
            "passes_threshold": self.passes_threshold,
            "domain_routing": self.domain_routing,
        }
