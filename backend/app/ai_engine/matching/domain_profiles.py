"""
Multi-domain matching profiles — weights tuned per industry vertical.

Future: load company-specific overrides from DB or recruiter config.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class DomainProfile:
    """Scoring weight profile for a hiring domain."""

    name: str
    required_skills_weight: float = 0.45
    preferred_skills_weight: float = 0.10
    inferred_skills_weight: float = 0.10
    experience_weight: float = 0.15
    education_weight: float = 0.08
    certification_weight: float = 0.07
    domain_alignment_weight: float = 0.05
    project_alignment_weight: float = 0.0
    role_fit_weight: float = 0.0


DOMAIN_PROFILES: Dict[str, DomainProfile] = {
    "software": DomainProfile(
        name="software",
        required_skills_weight=0.38,
        preferred_skills_weight=0.08,
        inferred_skills_weight=0.08,
        experience_weight=0.12,
        education_weight=0.06,
        certification_weight=0.04,
        domain_alignment_weight=0.05,
        project_alignment_weight=0.09,
        role_fit_weight=0.10,
    ),
    "aerospace": DomainProfile(
        name="aerospace",
        required_skills_weight=0.28,
        experience_weight=0.20,
        education_weight=0.12,
        certification_weight=0.10,
        inferred_skills_weight=0.05,
        domain_alignment_weight=0.22,
        project_alignment_weight=0.08,
        role_fit_weight=0.05,
    ),
    "mechanical": DomainProfile(
        name="mechanical",
        required_skills_weight=0.30,
        experience_weight=0.22,
        education_weight=0.12,
        certification_weight=0.08,
        inferred_skills_weight=0.05,
        domain_alignment_weight=0.18,
        project_alignment_weight=0.08,
        role_fit_weight=0.05,
    ),
    "electrical": DomainProfile(
        name="electrical",
        required_skills_weight=0.42,
        experience_weight=0.20,
        education_weight=0.15,
        certification_weight=0.10,
        inferred_skills_weight=0.05,
        domain_alignment_weight=0.08,
    ),
    "finance": DomainProfile(
        name="finance",
        required_skills_weight=0.35,
        preferred_skills_weight=0.10,
        certification_weight=0.20,
        education_weight=0.15,
        experience_weight=0.15,
        inferred_skills_weight=0.05,
    ),
    "healthcare": DomainProfile(
        name="healthcare",
        required_skills_weight=0.30,
        certification_weight=0.25,
        education_weight=0.20,
        experience_weight=0.15,
        preferred_skills_weight=0.05,
        inferred_skills_weight=0.05,
    ),
}


def get_domain_profile(name: str) -> DomainProfile:
    key = (name or "software").lower().strip()
    return DOMAIN_PROFILES.get(key, DOMAIN_PROFILES["software"])
