"""
Central confidence thresholds for extraction and ontology matching.

Keeps recruiter trust tunable via Settings without scattering magic numbers.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.config import get_settings


@dataclass(frozen=True)
class QualityThresholds:
    """Recruiter-grade gates applied before skills enter API/DB."""

    # Ontology direct mention minimum (synonym/canonical hits)
    ontology_direct_min: float = 0.72
    # Implied skills need higher bar — reduces over-inference noise
    ontology_inferred_min: float = 0.78
    # Vocabulary fallback (not in MIND) — avoid weak token promotion
    ontology_vocabulary_min: float = 0.72
    # Cross-domain category penalty floor (see entity_cleanup guards)
    ontology_cross_domain_min: float = 0.92
    # Hard caps to prevent 60+ skill inflation on noisy PDFs
    max_direct_skills: int = 40
    max_inferred_skills: int = 12
    max_total_skills: int = 48
    # Semantic match: inferred-only required hits count at this fraction
    inferred_required_credit: float = 0.55
    # Overall score dampening when match is mostly inferred
    score_inferred_dampen: float = 0.88


@lru_cache
def get_quality_thresholds() -> QualityThresholds:
    s = get_settings()
    return QualityThresholds(
        ontology_direct_min=s.ontology_direct_min_confidence,
        ontology_inferred_min=s.ontology_inferred_min_confidence,
        ontology_vocabulary_min=s.ontology_vocabulary_min_confidence,
        ontology_cross_domain_min=s.ontology_cross_domain_min_confidence,
        max_direct_skills=s.ontology_max_direct_skills,
        max_inferred_skills=s.ontology_max_inferred_skills,
        max_total_skills=s.ontology_max_total_skills,
        inferred_required_credit=s.match_inferred_required_credit,
        score_inferred_dampen=s.match_inferred_score_dampen,
    )
