"""
Auto-screening service — AI-first candidate ↔ dataset job role matching.

After resume upload, automatically:
  1. Build candidate profile (ontology-normalised skills)
  2. Pre-filter 2,160 job_roles by skill overlap (fast)
  3. Run full semantic match on top candidates
  4. Return ranked matches (no manual role pick required)

Architecture note: templates are activated to `Job` rows on demand so the existing
SemanticMatcher + ScreeningService pipeline stays unchanged.
"""

from __future__ import annotations

import logging
import time
from typing import List, Optional, Set, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai_engine.matching.domain_routing import (
    CandidateDomainContext,
    DomainRoutingAudit,
    build_candidate_domain_context,
    job_role_intelligence_from_role,
    prefilter_role_score,
)
from app.ai_engine.matching.match_analytics import match_tier
from app.config import get_settings
from app.models.job_role import JobRole
from app.models.resume import Resume
from app.models.screening import ScreeningResult
from app.services.candidate_profile_builder import build_candidate_profile
from app.services.matching_service import MatchingService
from app.services.screening_template_service import ScreeningTemplateService
from app.ai_engine.summarizer import ScreeningSummarizer
from app.models.company import Company

logger = logging.getLogger(__name__)
settings = get_settings()

# How many dataset roles to pre-filter vs full semantic match
_PREFILTER_LIMIT = 40
_SEMANTIC_LIMIT = 8
_SHORTLIST_THRESHOLD = 70.0

_EMPLOYMENT_LABELS = {
    "intern": "Internship",
    "full_time_fresher": "Full-time (Fresher)",
    "professional": "Professional",
    "misc": "Other",
}


def _employment_label(employment_type: str) -> str:
    return _EMPLOYMENT_LABELS.get(employment_type, employment_type.replace("_", " ").title())


class AutoScreeningService:
    def __init__(self, db: Session):
        self.db = db
        self.template_service = ScreeningTemplateService(db)
        self.matching_service = MatchingService(db)
        self.summarizer = ScreeningSummarizer()

    def auto_screen_resume(
        self,
        resume_id: int,
        prefilter_limit: int = _PREFILTER_LIMIT,
        semantic_limit: int = _SEMANTIC_LIMIT,
        persist: bool = True,
    ) -> Optional[dict]:
        """
        Match one resume against the best-fitting dataset job roles.
        Returns dict with matches list suitable for API schema.
        """
        t0 = time.perf_counter()
        resume = self.db.get(Resume, resume_id)
        if not resume:
            return None

        profile = build_candidate_profile(resume)
        candidate_skills = self._candidate_skill_set(profile)
        domain_ctx = self._domain_context_from_profile(profile, resume)

        if not candidate_skills:
            logger.warning("auto_screen resume_id=%s: no skills on profile", resume_id)
            return {
                "resume_id": resume_id,
                "screened_roles": 0,
                "matches": [],
                "domain_routing_audit": domain_ctx.to_dict(),
                "processing_ms": int((time.perf_counter() - t0) * 1000),
            }

        top_roles, routing_audit = self._prefilter_job_roles_domain_first(
            domain_ctx,
            candidate_skills,
            limit=prefilter_limit,
        )
        matches: List[dict] = []

        for job_role, company_name, overlap_score in top_roles[:semantic_limit]:
            try:
                activated = self.template_service.activate_template(job_role.id)
                if not activated:
                    continue
                job, _, _ = activated
                ri = (job.jd_parsed or {}).get("role_intelligence") or {}
                job_domain = ri.get("domain_profile") or job.domain_profile or "software"
                report = self.matching_service.match_profiles(resume, job, job_domain)

                req_skills = list(job.required_skills or [])[:12]
                req_total = len(job.required_skills or [])
                direct_n = report.required_direct_count
                inferred_n = report.required_inferred_count
                coverage = (direct_n + inferred_n * 0.55) / req_total * 100 if req_total else 0.0
                components = report.score_components or {}
                tpl = (job.jd_parsed or {}).get("screening_template") or {}

                matches.append(
                    {
                        "job_role_id": job_role.id,
                        "job_id": job.id,
                        "company_name": company_name,
                        "role_title": job_role.title,
                        "employment_type": job_role.employment_type,
                        "employment_type_label": _employment_label(job_role.employment_type),
                        "location": job_role.location or tpl.get("location"),
                        "match_score": round(report.overall_score, 2),
                        "skill_coverage": round(min(100.0, coverage), 1),
                        "direct_matches": direct_n,
                        "inferred_matches": inferred_n,
                        "required_skills": req_skills,
                        "matched_skills": report.matched_skills[:20],
                        "missing_skills": report.missing_skills[:15],
                        "domain_alignment": round(
                            components.get("domain_alignment", 0), 1
                        ),
                        "role_fit_score": round(components.get("role_fit", 0), 1),
                        "project_alignment_score": round(
                            components.get("project_alignment", 0), 1
                        ),
                        "score_components": components,
                        "match_tier": match_tier(report.overall_score),
                        "shortlisted": report.overall_score >= _SHORTLIST_THRESHOLD,
                        "domain_routing": report.domain_routing,
                        "job_primary_domain": ri.get("primary_domain"),
                        "job_role_family": ri.get("role_family"),
                        "_overlap": overlap_score,
                        "_sort": (
                            report.overall_score,
                            direct_n,
                            coverage,
                            -len(report.missing_skills),
                        ),
                    }
                )

                if persist:
                    try:
                        self._persist_screening(resume, job, report)
                    except Exception as persist_exc:
                        logger.warning(
                            "auto_screen persist failed role_id=%s resume_id=%s: %s",
                            job_role.id,
                            resume_id,
                            persist_exc,
                        )
            except Exception as exc:
                logger.warning(
                    "auto_screen failed role_id=%s resume_id=%s: %s",
                    job_role.id,
                    resume_id,
                    exc,
                )

        matches = self._dedupe_matches(matches)
        matches.sort(key=lambda m: m.pop("_sort"), reverse=True)
        for i, m in enumerate(matches, start=1):
            m["rank"] = i
            m.pop("_overlap", None)

        elapsed = int((time.perf_counter() - t0) * 1000)
        logger.info(
            "auto_screen resume_id=%s matches=%d ms=%d",
            resume_id,
            len(matches),
            elapsed,
        )
        return {
            "resume_id": resume_id,
            "screened_roles": len(matches),
            "matches": matches,
            "domain_routing_audit": routing_audit.to_dict(),
            "processing_ms": elapsed,
        }

    @staticmethod
    def _domain_context_from_profile(profile, resume: Resume) -> CandidateDomainContext:
        if profile.domain_context:
            from app.ai_engine.matching.domain_routing import DomainScoreEntry

            d = profile.domain_context
            return CandidateDomainContext(
                primary_family=d.get("primary_family", profile.primary_domain_family),
                primary_label=d.get("primary_label", "General"),
                primary_confidence=float(
                    d.get("primary_confidence") or profile.domain_confidence
                ),
                secondary_family=d.get("secondary_family"),
                secondary_confidence=float(d.get("secondary_confidence") or 0),
                domain_scores=[
                    DomainScoreEntry(
                        family=x.get("family", "general"),
                        label=x.get("label", ""),
                        confidence=float(x.get("confidence") or 0),
                        source=x.get("source", "combined"),
                    )
                    for x in d.get("domain_scores") or []
                ],
                compatible_families=list(d.get("compatible_families") or []),
                rejected_families=list(d.get("rejected_families") or []),
                specialty_skill_hits=list(d.get("specialty_skill_hits") or []),
                cross_domain_allowed=bool(d.get("cross_domain_allowed")),
            )
        return build_candidate_domain_context(
            extracted_domains=list(resume.domains or profile.domains or []),
            resume_text=resume.resume_text or resume.raw_text or "",
            skills=profile.all_skills,
            experience_titles=profile.experience_titles,
            summary=profile.summary,
        )

    def _prefilter_job_roles_domain_first(
        self,
        domain_ctx: CandidateDomainContext,
        candidate_skills: Set[str],
        limit: int,
    ) -> Tuple[List[Tuple[JobRole, str, float]], DomainRoutingAudit]:
        """
        Domain-first routing: filter incompatible role families before skill overlap.
        """
        audit = DomainRoutingAudit(
            candidate_context=domain_ctx.to_dict(),
            compatible_role_families=[],
            rejected_role_families=[],
        )
        rows = self.db.execute(
            select(JobRole, Company.name)
            .join(Company, Company.id == JobRole.company_id)
            .where(JobRole.is_active.is_(True))
        ).all()

        scored: List[Tuple[JobRole, str, float, dict]] = []
        gated_samples: List[dict] = []

        for role, company_name in rows:
            audit.roles_considered += 1
            role_skills = {
                str(s).strip().lower()
                for s in (role.required_skills or [])
                if s and str(s).strip()
            }
            if not role_skills:
                continue

            job_intel = job_role_intelligence_from_role(role)
            pre_score, gate = prefilter_role_score(
                domain_ctx,
                job_intel,
                candidate_skills,
                role_skills,
                role.title,
            )

            if pre_score <= 0.01 and gate.hard_reject:
                audit.roles_gated_out += 1
                if len(gated_samples) < 8:
                    gated_samples.append({
                        "company_name": company_name,
                        "role_title": role.title,
                        "role_family": job_intel.role_family,
                        "job_domain": job_intel.primary_domain,
                        "reason": gate.reason,
                    })
                if job_intel.role_family not in audit.rejected_role_families:
                    audit.rejected_role_families.append(job_intel.role_family)
                continue

            if job_intel.role_family not in audit.compatible_role_families:
                audit.compatible_role_families.append(job_intel.role_family)

            scored.append((role, company_name, pre_score, gate.to_dict()))

        audit.gated_samples = gated_samples
        scored.sort(key=lambda x: x[2], reverse=True)
        top = [(r, c, s) for r, c, s, _ in scored[:limit]]
        return top, audit

    @staticmethod
    def _dedupe_matches(matches: List[dict]) -> List[dict]:
        """Keep best score per company + role title (dataset has duplicate postings)."""
        best: dict[tuple[str, str], dict] = {}
        for m in matches:
            key = (m["company_name"].lower().strip(), m["role_title"].lower().strip())
            if key not in best or m["match_score"] > best[key]["match_score"]:
                best[key] = m
        return list(best.values())

    def list_screening_role_options(self, limit: int = 80) -> List[dict]:
        """
        Roles available for manual screening dropdown.
        Returns activated Jobs plus quick-activate options from top templates.
        """
        from app.models.job import Job

        options: List[dict] = []
        jobs = self.db.scalars(
            select(Job).where(Job.is_active.is_(True)).order_by(Job.created_at.desc()).limit(50)
        ).all()
        for job in jobs:
            tpl = (job.jd_parsed or {}).get("screening_template") or {}
            options.append(
                {
                    "job_id": job.id,
                    "job_role_id": tpl.get("job_role_id"),
                    "label": job.title,
                    "company_name": tpl.get("company_name"),
                    "role_title": job.title.split(" — ")[-1] if " — " in job.title else job.title,
                    "required_skills_count": len(job.required_skills or []),
                    "from_dataset": bool(tpl.get("job_role_id")),
                }
            )

        if len(options) >= limit:
            return options[:limit]

        rows = self.db.execute(
            select(JobRole, Company.name)
            .join(Company, Company.id == JobRole.company_id)
            .where(JobRole.is_active.is_(True))
            .order_by(Company.name.asc())
            .limit(limit - len(options))
        ).all()

        existing_role_ids = {o["job_role_id"] for o in options if o.get("job_role_id")}

        for role, company_name in rows:
            if role.id in existing_role_ids:
                continue
            options.append(
                {
                    "job_id": 0,
                    "job_role_id": role.id,
                    "label": f"{company_name} — {role.title}",
                    "company_name": company_name,
                    "role_title": role.title,
                    "required_skills_count": len(role.required_skills or []),
                    "from_dataset": True,
                }
            )

        return options[:limit]

    def _candidate_skill_set(self, profile) -> Set[str]:
        skills: Set[str] = set()
        for s in profile.canonical_skills + profile.inferred_skills + profile.all_skills:
            if s:
                skills.add(str(s).strip().lower())
        return skills

    @staticmethod
    def _rule_based_summary(resume: Resume, job, report) -> str:
        name = resume.candidate_name or f"Resume #{resume.id}"
        matched = ", ".join(report.matched_skills[:12]) or "none"
        missing = ", ".join(report.missing_skills[:10]) or "none"
        tpl = (job.jd_parsed or {}).get("screening_template") or {}
        company = tpl.get("company_name") or ""
        company_bit = f" at {company}" if company else ""
        return (
            f"{name} scored {report.overall_score:.1f}% for "
            f"'{job.title}'{company_bit}. "
            f"Engine-matched skills: {matched}. Gaps vs role requirements: {missing}."
        )

    def _persist_screening(self, resume: Resume, job, report) -> None:
        existing = self.db.execute(
            select(ScreeningResult).where(
                ScreeningResult.resume_id == resume.id,
                ScreeningResult.job_id == job.id,
            )
        ).scalar_one_or_none()
        if existing:
            self.db.delete(existing)
            self.db.flush()

        try:
            summary = self.summarizer.summarize_from_screening(resume, job, report)
        except Exception as exc:
            logger.warning(
                "Grounded summary failed resume_id=%s job_id=%s, using rule-based: %s",
                resume.id,
                job.id,
                exc,
            )
            summary = self._rule_based_summary(resume, job, report)
        row = ScreeningResult(
            resume_id=resume.id,
            job_id=job.id,
            match_score=report.overall_score,
            matched_skills=report.matched_skills,
            missing_skills=report.missing_skills,
            ai_summary=summary,
            skill_breakdown={
                **report.score_breakdown,
                "score_components": report.score_components,
                "semantic": True,
                "auto_screened": True,
                "recommendations": report.recommendations,
            },
        )
        self.db.add(row)
        self.db.flush()
