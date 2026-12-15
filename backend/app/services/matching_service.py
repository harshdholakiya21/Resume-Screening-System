"""
Matching service — semantic resume ↔ job matching for API layer.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.ai_engine.matching.semantic_matcher import SemanticMatcher
from app.ai_engine.matching.types import JobRequirements, MatchReport
from app.config import get_settings
from app.models.job import Job
from app.models.resume import Resume
from app.services.candidate_profile_builder import build_candidate_profile
from app.services.job_service import JobService
from app.services.resume_service import ResumeService

settings = get_settings()


class MatchingService:
    """Orchestrate ontology-aware matching for resumes and jobs."""

    def __init__(self, db: Session, domain_profile: str = "software"):
        self.db = db
        self.matcher = SemanticMatcher(
            threshold=settings.skill_match_threshold,
            domain_profile=domain_profile,
        )
        self.resume_service = ResumeService(db)
        self.job_service = JobService(db)

    def match_resume_to_job(
        self,
        resume_id: int,
        job_id: int,
        domain_profile: Optional[str] = None,
    ) -> Optional[MatchReport]:
        resume = self.resume_service.get_by_id(resume_id)
        job = self.job_service.get_by_id(job_id)
        if not resume or not job:
            return None

        if domain_profile:
            self.matcher.scoring.profile = self.matcher.scoring.profile  # noqa
            from app.ai_engine.matching.domain_profiles import get_domain_profile
            self.matcher.scoring.profile = get_domain_profile(domain_profile)

        candidate = build_candidate_profile(resume)
        requirements = self._job_to_requirements(job, domain_profile)
        return self.matcher.match(candidate, requirements)

    def match_profiles(
        self,
        resume: Resume,
        job: Job,
        domain_profile: str = "software",
    ) -> MatchReport:
        from app.ai_engine.matching.domain_profiles import get_domain_profile

        self.matcher.scoring.profile = get_domain_profile(domain_profile)
        return self.matcher.match(
            build_candidate_profile(resume),
            self._job_to_requirements(job, domain_profile),
        )

    @staticmethod
    def _job_to_requirements(job: Job, domain_profile: Optional[str]) -> JobRequirements:
        # Prefer new structured columns; fall back to legacy metadata_ JSONB
        meta = getattr(job, "metadata_", None) or {}
        tpl = (getattr(job, "jd_parsed", None) or {}).get("screening_template") or {}
        ri = tpl.get("role_intelligence") or {}
        prof = (
            domain_profile
            or getattr(job, "domain_profile", None)
            or ri.get("domain_profile")
            or meta.get("domain_profile")
            or "software"
        )
        return JobRequirements(
            job_id=job.id,
            title=job.title or "",
            required_skills=list(job.required_skills or []),
            preferred_skills=list(job.preferred_skills or []),
            domains=list(getattr(job, "domains", None) or meta.get("domains") or []),
            employment_type=tpl.get("employment_type"),
            location=tpl.get("location"),
            min_experience_years=(
                getattr(job, "min_experience_years", None)
                or meta.get("min_experience_years")
            ),
            education_keywords=list(
                getattr(job, "education_requirements", None)
                or meta.get("education_keywords") or []
            ),
            certification_keywords=list(
                getattr(job, "certification_requirements", None)
                or meta.get("certification_keywords") or []
            ),
            domain_profile=prof,
            primary_domain=ri.get("primary_domain") or prof,
            role_family=ri.get("role_family") or "general",
        )
