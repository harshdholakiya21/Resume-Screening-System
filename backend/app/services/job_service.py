"""
Job service — CRUD + JD intelligence integration.
"""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.job import Job
from app.schemas.job import JobCreate, JobUpdate


class JobService:
    def __init__(self, db: Session):
        self.db = db

    def list_jobs(self, active_only: bool = True) -> List[Job]:
        query = select(Job).order_by(Job.created_at.desc())
        if active_only:
            query = query.where(Job.is_active.is_(True))
        result = self.db.execute(query)
        return list(result.scalars().all())

    def get_by_id(self, job_id: int) -> Optional[Job]:
        return self.db.get(Job, job_id)

    def create_job(self, payload: JobCreate) -> Job:
        job = Job(
            title=payload.title,
            description=payload.description,
            required_skills=payload.required_skills or [],
            preferred_skills=payload.preferred_skills or [],
            optional_skills=payload.optional_skills or [],
            domains=payload.domains or [],
            responsibilities=payload.responsibilities or [],
            education_requirements=payload.education_requirements or [],
            certification_requirements=payload.certification_requirements or [],
            min_experience_years=payload.min_experience_years,
            domain_profile=payload.domain_profile or "software",
            jd_raw_text=payload.jd_raw_text,
        )
        self.db.add(job)
        self.db.flush()
        self.db.refresh(job)
        return job

    def update_job(self, job_id: int, payload: JobUpdate) -> Optional[Job]:
        job = self.get_by_id(job_id)
        if not job:
            return None
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            if hasattr(job, key):
                setattr(job, key, value)
        self.db.flush()
        self.db.refresh(job)
        return job

    def delete_job(self, job_id: int) -> bool:
        job = self.get_by_id(job_id)
        if not job:
            return False
        self.db.delete(job)
        return True

    def apply_jd_intelligence(self, job: Job, parsed: "JobIntelligenceResult") -> Job:  # noqa: F821
        """
        Populate job fields from JD parser output.
        The recruiter can review / override before saving.
        """
        if parsed.required_skills:
            job.required_skills = parsed.required_skills
        if parsed.preferred_skills:
            job.preferred_skills = parsed.preferred_skills
        if parsed.optional_skills:
            job.optional_skills = parsed.optional_skills
        if parsed.domains:
            job.domains = parsed.domains
        if parsed.responsibilities:
            job.responsibilities = parsed.responsibilities
        if parsed.education_requirements:
            job.education_requirements = parsed.education_requirements
        if parsed.certification_requirements:
            job.certification_requirements = parsed.certification_requirements
        if parsed.min_experience_years is not None:
            job.min_experience_years = parsed.min_experience_years
        if parsed.domain_profile:
            job.domain_profile = parsed.domain_profile
        job.jd_parsed = parsed.to_dict()
        self.db.flush()
        self.db.refresh(job)
        return job
