"""
Screening template service — dataset-powered screening requirements.

Architecture:
  PostgreSQL hiring dataset (companies + job_roles from ETL)
      ↓ search / filter (recruiter picks company + role)
      ↓ ScreeningTemplateService.activate_template()
      ↓ ontology-normalised skills + domain profile
      ↓ `Job` row (recruiter screening requirement — NOT a public job posting)
      ↓ SemanticMatcher + ScreeningService (existing pipeline)

Custom requirements still use JobService.create_job() directly.
"""

from __future__ import annotations

import logging
import re
from typing import List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.job import Job
from app.models.job_role import JobRole
from app.ontology.service import OntologyService, is_ontology_ready
from app.ai_engine.matching.domain_routing import classify_job_role_intelligence
from app.utils.entity_cleanup import normalize_engineering_term

logger = logging.getLogger(__name__)

_EMPLOYMENT_LABELS = {
    "intern": "Internship",
    "full_time_fresher": "Full-time (Fresher)",
    "professional": "Professional",
    "misc": "Other",
}

_EXP_YEARS_RE = re.compile(r"(\d+)\+?\s*(?:-\s*\d+)?\s*(?:years?|yrs?)", re.I)


class ScreeningTemplateService:
    def __init__(self, db: Session):
        self.db = db

    def dataset_stats(self) -> dict:
        companies = self.db.scalar(select(func.count(Company.id))) or 0
        roles = self.db.scalar(select(func.count(JobRole.id))) or 0
        active = self.db.scalar(
            select(func.count(JobRole.id)).where(JobRole.is_active.is_(True))
        ) or 0
        types = list(
            self.db.scalars(
                select(JobRole.employment_type)
                .distinct()
                .order_by(JobRole.employment_type)
            ).all()
        )
        return {
            "companies": companies,
            "job_roles": roles,
            "active_job_roles": active,
            "employment_types": types,
        }

    def search_templates(
        self,
        *,
        q: Optional[str] = None,
        company_id: Optional[int] = None,
        employment_type: Optional[str] = None,
        domain: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[List[dict], int]:
        """
        Search preloaded job_roles joined with companies.
        `domain` filters employment_type / source_sheet / title keywords (lightweight).
        """
        base = (
            select(JobRole, Company.name)
            .join(Company, Company.id == JobRole.company_id)
            .where(JobRole.is_active.is_(True))
        )

        if company_id:
            base = base.where(JobRole.company_id == company_id)
        if employment_type:
            base = base.where(JobRole.employment_type == employment_type)
        if q:
            pattern = f"%{q.strip()}%"
            base = base.where(
                or_(
                    JobRole.title.ilike(pattern),
                    Company.name.ilike(pattern),
                    JobRole.location.ilike(pattern),
                )
            )
        if domain:
            dpat = f"%{domain.strip().lower()}%"
            base = base.where(
                or_(
                    JobRole.title.ilike(dpat),
                    JobRole.source_sheet.ilike(dpat),
                    JobRole.experience.ilike(dpat),
                )
            )

        count_q = select(func.count(JobRole.id)).join(
            Company, Company.id == JobRole.company_id
        ).where(JobRole.is_active.is_(True))
        if company_id:
            count_q = count_q.where(JobRole.company_id == company_id)
        if employment_type:
            count_q = count_q.where(JobRole.employment_type == employment_type)
        if q:
            pattern = f"%{q.strip()}%"
            count_q = count_q.where(
                or_(
                    JobRole.title.ilike(pattern),
                    Company.name.ilike(pattern),
                    JobRole.location.ilike(pattern),
                )
            )
        if domain:
            dpat = f"%{domain.strip().lower()}%"
            count_q = count_q.where(
                or_(
                    JobRole.title.ilike(dpat),
                    JobRole.source_sheet.ilike(dpat),
                    JobRole.experience.ilike(dpat),
                )
            )
        total = self.db.scalar(count_q) or 0

        rows = self.db.execute(
            base.order_by(Company.name.asc(), JobRole.title.asc())
            .offset(skip)
            .limit(min(limit, 100))
        ).all()

        previews = [self._preview_from_role(role, company_name) for role, company_name in rows]
        return previews, total

    def get_template_preview(self, job_role_id: int) -> Optional[dict]:
        row = self.db.execute(
            select(JobRole, Company.name)
            .join(Company, Company.id == JobRole.company_id)
            .where(JobRole.id == job_role_id)
        ).first()
        if not row:
            return None
        role, company_name = row
        return self._preview_from_role(role, company_name)

    def activate_template(self, job_role_id: int) -> Optional[Tuple[Job, bool, dict]]:
        """
        Create or reuse a `Job` screening requirement from a dataset template.
        Returns (job, created, preview_dict).
        """
        preview = self.get_template_preview(job_role_id)
        if not preview:
            return None

        existing = self._find_job_for_template(job_role_id)
        if existing:
            return existing, False, preview

        role = self.db.get(JobRole, job_role_id)
        if not role:
            return None

        company_name = preview["company_name"]
        title = f"{company_name} — {role.title}"[:255]
        if len(title) > 255:
            title = title[:252] + "..."

        job = Job(
            title=title,
            description=(
                f"Screening requirement sourced from hiring dataset: "
                f"{company_name} · {role.title} ({preview['employment_type_label']})."
            ),
            required_skills=preview["normalized_skills"] or preview["required_skills"],
            preferred_skills=[],
            optional_skills=[],
            domains=preview["domains"],
            min_experience_years=preview.get("min_experience_years"),
            domain_profile=preview["domain_profile"],
            jd_parsed={
                "screening_template": {
                    "job_role_id": job_role_id,
                    "company_id": role.company_id,
                    "company_name": company_name,
                    "employment_type": role.employment_type,
                    "location": role.location,
                    "source_sheet": role.source_sheet,
                    "raw_required_skills": preview["required_skills"],
                },
                "ontology_version": preview["ontology_version"],
                "role_intelligence": preview.get("role_intelligence"),
            },
            is_active=True,
        )
        self.db.add(job)
        self.db.flush()
        self.db.refresh(job)
        logger.info(
            "Activated screening template job_role_id=%s → job_id=%s",
            job_role_id,
            job.id,
        )
        return job, True, preview

    def _find_job_for_template(self, job_role_id: int) -> Optional[Job]:
        """Reuse an active screening Job already linked to this template."""
        jobs = self.db.scalars(
            select(Job).where(Job.is_active.is_(True)).order_by(Job.created_at.desc())
        ).all()
        for job in jobs:
            tpl = (job.jd_parsed or {}).get("screening_template") or {}
            if tpl.get("job_role_id") == job_role_id:
                return job
        return None

    def _preview_from_role(self, role: JobRole, company_name: str) -> dict:
        raw_skills = [
            normalize_engineering_term(s)
            for s in (role.required_skills or [])
            if s and str(s).strip()
        ]
        normalized, ontology_version = self._normalize_skills(raw_skills)

        role_intel = classify_job_role_intelligence(
            role.title,
            raw_skills,
            role.experience,
        )
        domain_profile = role_intel.domain_profile
        domains = [role_intel.primary_domain]
        if role_intel.secondary_domain:
            domains.append(role_intel.secondary_domain)

        # Persist classification on dataset row for domain-first auto-screen
        meta = dict(role.raw_metadata or {})
        meta["role_intelligence"] = role_intel.to_dict()
        role.raw_metadata = meta

        return {
            "job_role_id": role.id,
            "company_id": role.company_id,
            "company_name": company_name,
            "title": role.title,
            "employment_type": role.employment_type,
            "employment_type_label": _EMPLOYMENT_LABELS.get(
                role.employment_type, role.employment_type
            ),
            "source_sheet": role.source_sheet,
            "location": role.location,
            "experience": role.experience,
            "required_skills": raw_skills,
            "normalized_skills": normalized,
            "domain_profile": domain_profile,
            "domains": domains,
            "role_intelligence": role_intel.to_dict(),
            "ontology_version": ontology_version,
            "min_experience_years": self._parse_experience_years(role.experience),
            "job_link": role.job_link,
            "posted_date": role.posted_date,
        }

    @staticmethod
    def _normalize_skills(skills: List[str]) -> Tuple[List[str], str]:
        if not skills or not is_ontology_ready():
            seen: set[str] = set()
            out = []
            for s in skills:
                k = s.lower()
                if k not in seen:
                    seen.add(k)
                    out.append(s)
            return out[:40], "raw"

        try:
            service = OntologyService()
            direct, _, _ = service.normalizer.normalize_batch(skills[:60])
            names = []
            seen = set()
            for m in direct:
                n = m.canonical_name
                if n.lower() not in seen:
                    seen.add(n.lower())
                    names.append(n)
            version = getattr(service.cache, "VERSION", "mind_1.0")
            return names[:40], version
        except Exception as exc:
            logger.warning("Template skill normalization failed: %s", exc)
            return skills[:40], "raw"

    @staticmethod
    def _parse_experience_years(text: Optional[str]) -> Optional[float]:
        if not text:
            return None
        matches = _EXP_YEARS_RE.findall(text)
        if not matches:
            return None
        return float(min(int(y) for y in matches))
