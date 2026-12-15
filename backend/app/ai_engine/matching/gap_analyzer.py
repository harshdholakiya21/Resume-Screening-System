"""
Skill-gap analysis — missing requirements and improvement paths.
"""

from __future__ import annotations

from typing import Any, Dict, List

from app.ai_engine.matching.types import CandidateProfile, JobRequirements


class GapAnalyzer:
    """Produce recruiter-readable gap analysis from match results."""

    def analyze(
        self,
        job: JobRequirements,
        candidate: CandidateProfile,
        missing_skills: List[str],
        inferred_strengths: List[str],
        domain_alignment: List[str],
    ) -> Dict[str, Any]:
        gaps: List[Dict[str, str]] = []
        for skill in missing_skills[:15]:
            gaps.append({
                "type": "missing_skill",
                "item": skill,
                "priority": "high" if skill in job.required_skills else "medium",
                "suggestion": f"Develop or highlight experience with {skill}",
            })

        cert_gaps = self._certification_gaps(job, candidate)
        exp_gaps = self._experience_gaps(job, candidate)

        return {
            "missing_skills": missing_skills,
            "skill_gaps": gaps,
            "certification_gaps": cert_gaps,
            "experience_gaps": exp_gaps,
            "inferred_strengths": inferred_strengths,
            "domain_alignment": domain_alignment,
            "gap_count": len(gaps) + len(cert_gaps) + len(exp_gaps),
        }

    def _certification_gaps(
        self,
        job: JobRequirements,
        candidate: CandidateProfile,
    ) -> List[str]:
        if not job.certification_keywords:
            return []
        cand_lower = " ".join(candidate.certifications).lower()
        return [
            kw
            for kw in job.certification_keywords
            if kw.lower() not in cand_lower
        ][:5]

    def _experience_gaps(
        self,
        job: JobRequirements,
        candidate: CandidateProfile,
    ) -> List[str]:
        gaps: List[str] = []
        if job.min_experience_years and candidate.experience_years is not None:
            if candidate.experience_years < job.min_experience_years:
                gaps.append(
                    f"Improve experience depth: {candidate.experience_years:.0f}y "
                    f"vs {job.min_experience_years:.0f}y required"
                )
        return gaps
