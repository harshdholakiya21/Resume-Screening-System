"""
Weighted recruiter scoring engine.

Combines required/preferred skills, inferred capabilities, experience,
education, certifications, domain, project stack, and role-title fit.

Empty job requirements no longer inject free points (75/80 defaults);
weights renormalize so scores spread across real overlap.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from app.ai_engine.matching.domain_profiles import DomainProfile, get_domain_profile
from app.ai_engine.matching.types import CandidateProfile, JobRequirements
from app.quality.thresholds import get_quality_thresholds


class ScoringEngine:
    """Apply domain-weighted scoring to match components."""

    def __init__(self, domain_profile: str = "software") -> None:
        self.profile: DomainProfile = get_domain_profile(domain_profile)

    def score(
        self,
        job: JobRequirements,
        candidate: CandidateProfile,
        *,
        required_matched: List[str],
        required_missing: List[str],
        preferred_matched: List[str],
        inferred_matched: List[str],
        domain_overlap: List[str],
        experience_score: float,
        education_score: float,
        certification_score: float,
        project_score: float,
        role_fit_score: float,
        required_matched_direct: List[str] | None = None,
        required_matched_inferred: List[str] | None = None,
    ) -> Tuple[float, Dict[str, float], Dict[str, float]]:
        """
        Returns (overall 0–100, weighted breakdown, raw component % for UI).
        """
        p = self.profile
        n_required = len(job.required_skills) or 1
        thresholds = get_quality_thresholds()

        direct = required_matched_direct or []
        inferred_req = required_matched_inferred or []

        if direct or inferred_req:
            required_pct = min(
                100.0,
                len(direct) / n_required * 100.0
                + len(inferred_req) / n_required * 100.0
                * thresholds.inferred_required_credit,
            )
        else:
            required_pct = len(required_matched) / n_required * 100.0

        n_preferred = len(job.preferred_skills) or 1
        preferred_pct = (
            len(preferred_matched) / n_preferred * 100.0 if job.preferred_skills else 0.0
        )

        inferred_pct = (
            len(inferred_matched) / max(1, len(required_missing)) * 100.0
            if required_missing
            else min(100.0, len(inferred_matched) * 6.0)
        )

        if job.domains:
            domain_pct = len(domain_overlap) / max(1, len(job.domains)) * 100.0
        else:
            # Use job primary domain vs candidate family when job tags missing
            cand_family = getattr(candidate, "primary_domain_family", None) or "general"
            job_family = getattr(job, "primary_domain", None) or job.domain_profile
            if cand_family and job_family:
                from app.ai_engine.matching.domain_routing import domain_compatibility

                domain_pct = domain_compatibility(cand_family, job_family) * 100.0
            else:
                domain_pct = 40.0 if domain_overlap else 20.0

        raw = {
            "required_skills": required_pct,
            "preferred_skills": preferred_pct,
            "inferred_capabilities": inferred_pct,
            "experience": experience_score,
            "education": education_score,
            "certifications": certification_score,
            "domain_alignment": domain_pct,
            "project_alignment": project_score,
            "role_fit": role_fit_score,
        }

        active_weights = self._active_weights(job, p)
        breakdown = {
            key: round(raw[key] * active_weights[key], 2)
            for key in active_weights
        }

        overall = min(100.0, sum(breakdown.values()))

        # Penalize heavy reliance on inferred required matches
        if inferred_req and len(inferred_req) > len(direct):
            overall *= thresholds.score_inferred_dampen

        # Small bonus for strong direct coverage (spreads top matches)
        if n_required >= 2 and len(direct) == n_required:
            overall = min(100.0, overall + 2.5)

        overall = round(overall, 2)
        breakdown["overall"] = overall

        from app.ai_engine.matching.match_analytics import raw_score_components

        components = raw_score_components(
            required_pct=required_pct,
            preferred_pct=preferred_pct,
            inferred_pct=inferred_pct,
            experience_pct=experience_score,
            education_pct=education_score,
            certification_pct=certification_score,
            domain_pct=domain_pct,
            project_pct=project_score,
            role_fit_pct=role_fit_score,
        )

        return overall, breakdown, components

    @staticmethod
    def _active_weights(job: JobRequirements, profile: DomainProfile) -> Dict[str, float]:
        """Renormalize weights — skip education/certs when job has no requirements."""
        base: Dict[str, float] = {
            "required_skills": profile.required_skills_weight,
            "preferred_skills": profile.preferred_skills_weight,
            "inferred_capabilities": profile.inferred_skills_weight,
            "experience": profile.experience_weight,
            "education": profile.education_weight,
            "certifications": profile.certification_weight,
            "domain_alignment": profile.domain_alignment_weight,
            "project_alignment": profile.project_alignment_weight,
            "role_fit": profile.role_fit_weight,
        }

        if not job.preferred_skills:
            base["preferred_skills"] = 0.0
        if not job.education_keywords:
            base["education"] = 0.0
        if not job.certification_keywords:
            base["certifications"] = 0.0

        total = sum(base.values()) or 1.0
        return {k: v / total for k, v in base.items() if v > 0}

    @staticmethod
    def experience_alignment(
        candidate_years: float | None,
        min_years: float | None,
    ) -> float:
        """0–100 experience fit vs stated minimum."""
        if min_years is None or min_years <= 0:
            return 50.0
        if candidate_years is None:
            return 35.0
        if candidate_years >= min_years:
            return min(100.0, 68.0 + (candidate_years - min_years) * 6.0)
        ratio = candidate_years / min_years
        return max(0.0, ratio * 65.0)

    @staticmethod
    def keyword_overlap_score(
        candidate_items: List[str],
        required_keywords: List[str],
    ) -> float:
        if not required_keywords:
            return 50.0
        cand = {c.lower() for c in candidate_items}
        hits = sum(
            1
            for kw in required_keywords
            if any(kw.lower() in c or c in kw.lower() for c in cand)
        )
        return hits / len(required_keywords) * 100.0
