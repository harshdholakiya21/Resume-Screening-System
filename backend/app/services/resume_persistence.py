"""
Persist Resume Intelligence output into hybrid relational + JSONB schema.

Called after extraction on upload — populates normalized child tables
for recruiter analytics while preserving extracted_details JSONB snapshot.
"""

from __future__ import annotations

import re
from typing import Optional

from app.ai_engine.resume_intelligence.models import ResumeIntelligenceResult
from app.models.resume import Resume
from app.models.resume_entities import (
    ResumeAchievement,
    ResumeCertification,
    ResumeDomain,
    ResumeEducation,
    ResumeExperience,
    ResumeProject,
    ResumeSkill,
)

DATE_SPLIT_RE = re.compile(
    r"(?:\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*)?"
    r"(\d{4})\s*[-–—to]+\s*"
    r"(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*)?"
    r"(\d{4}|Present|Current|Now)",
    re.IGNORECASE,
)
RANK_RE = re.compile(r"\b(?:top\s*)?(\d{1,3})(?:st|nd|rd|th)?\b", re.I)


def _parse_duration(duration: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    if not duration:
        return None, None
    m = DATE_SPLIT_RE.search(duration)
    if m:
        return m.group(1), m.group(2)
    years = re.findall(r"\b(19|20)\d{2}\b", duration)
    if len(years) >= 2:
        return years[0], years[-1]
    if len(years) == 1:
        return None, years[0]
    return None, None


def _extract_rank(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    m = RANK_RE.search(text)
    return m.group(0) if m else None


def apply_intelligence_to_resume(
    resume: Resume,
    intelligence: ResumeIntelligenceResult,
    parse_meta: dict,
) -> None:
    """
    Map intelligence engine output → Resume row + normalized children.
    """
    p = intelligence.personal_info
    details_dict = intelligence.to_dict()

    resume.candidate_name = p.full_name
    resume.email = p.email
    resume.phone = p.phone
    resume.location = p.location
    resume.linkedin_url = p.linkedin
    resume.github_url = p.github
    resume.portfolio_url = p.portfolio
    resume.summary = intelligence.summary
    resume.resume_text = resume.raw_text  # set by caller before this
    resume.confidence_score = intelligence.extraction_meta.overall_confidence
    resume.domains = intelligence.domains
    resume.extracted_details = details_dict
    resume.extracted_skills = intelligence.skills.flat_list()
    resume.metadata_ = {
        **parse_meta,
        "intelligence_version": intelligence.extraction_meta.engine_version,
        "spacy_enabled": intelligence.extraction_meta.spacy_enabled,
        "section_coverage": intelligence.extraction_meta.section_coverage,
    }

    _clear_children(resume)
    _persist_education(resume, intelligence)
    _persist_experience(resume, intelligence)
    _persist_projects(resume, intelligence)
    _persist_certifications(resume, intelligence)
    _persist_achievements(resume, intelligence)
    _persist_skills(resume, intelligence)
    _persist_domains(resume, intelligence)


def _clear_children(resume: Resume) -> None:
    """Reset ORM collections before repopulating (upload is always fresh)."""
    resume.education_records.clear()
    resume.experience_records.clear()
    resume.project_records.clear()
    resume.certification_records.clear()
    resume.achievement_records.clear()
    resume.skill_records.clear()
    resume.domain_records.clear()


def _trunc(value: str | None, limit: int) -> str | None:
    """Truncate a string to fit a VARCHAR column — last-resort safety net."""
    return value[:limit] if value and len(value) > limit else value


def _persist_education(resume: Resume, intel: ResumeIntelligenceResult) -> None:
    for edu in intel.education:
        institution = edu.university or edu.college
        resume.education_records.append(
            ResumeEducation(
                degree=_trunc(edu.degree, 255),
                specialization=_trunc(edu.specialization, 255),
                institution=_trunc(institution, 512),
                cgpa=_trunc(edu.cgpa, 32),
                start_year=None,
                end_year=_trunc(edu.graduation_year, 16),
            )
        )


def _persist_experience(resume: Resume, intel: ResumeIntelligenceResult) -> None:
    for exp in intel.experience:
        start, end = _parse_duration(exp.duration)
        desc = "\n".join(exp.responsibilities) if exp.responsibilities else None
        resume.experience_records.append(
            ResumeExperience(
                company_name=exp.company_name,
                role=exp.role,
                duration=exp.duration,
                start_date=start,
                end_date=end,
                description=desc,
                technologies=exp.technologies or [],
            )
        )


def _persist_projects(resume: Resume, intel: ResumeIntelligenceResult) -> None:
    for proj in intel.projects:
        resume.project_records.append(
            ResumeProject(
                project_name=proj.project_name,
                description=proj.description,
                technologies=proj.technologies or [],
                github_link=proj.github_link,
                live_link=proj.live_link,
            )
        )


def _persist_certifications(resume: Resume, intel: ResumeIntelligenceResult) -> None:
    for cert in intel.certifications:
        resume.certification_records.append(
            ResumeCertification(
                certificate_name=cert.title,
                issuer=cert.issuer,
                issue_date=cert.issue_date,
                skills=cert.related_skills or [],
            )
        )


def _persist_achievements(resume: Resume, intel: ResumeIntelligenceResult) -> None:
    for ach in intel.achievements:
        resume.achievement_records.append(
            ResumeAchievement(
                title=ach.title,
                description=ach.description,
                achievement_type=ach.category,
                rank=_extract_rank(ach.title or ach.description),
            )
        )


def _persist_skills(resume: Resume, intel: ResumeIntelligenceResult) -> None:
    """Persist skills with ontology metadata when available."""
    skills = intel.skills
    default_conf = intel.extraction_meta.overall_confidence
    ontology_conf = intel.extraction_meta.ontology_confidence or default_conf

    # Build lookup: canonical_name -> ontology match metadata
    match_lookup: dict[str, dict] = {}
    ont = intel.ontology_intelligence or {}
    for key in ("direct_matches", "inferred_matches"):
        for entry in ont.get(key, []) or []:
            cname = entry.get("canonical_name")
            if cname:
                match_lookup[cname] = entry

    persisted: set[str] = set()

    def _append_skill(
        name: str,
        category: str,
        *,
        inferred: bool = False,
    ) -> None:
        key = f"{category}:{name}"
        if key in persisted:
            return
        persisted.add(key)
        meta = match_lookup.get(name, {})
        resume.skill_records.append(
            ResumeSkill(
                skill_name=name,
                skill_category=category,
                confidence=meta.get("confidence") or ontology_conf,
                canonical_name=meta.get("canonical_name") or name,
                inferred=inferred or meta.get("source") == "inferred",
                ontology_confidence=meta.get("confidence") or ontology_conf,
                match_source=meta.get("source") or "vocabulary",
            )
        )

    for category, items in skills.to_dict().items():
        if not items or category in ("soft_skills",):
            continue
        for name in items:
            meta = match_lookup.get(name, {})
            _append_skill(
                name,
                category,
                inferred=meta.get("source") == "inferred",
            )

    for name in intel.soft_skills:
        _append_skill(name, "soft_skills")


def _persist_domains(resume: Resume, intel: ResumeIntelligenceResult) -> None:
    conf = intel.extraction_meta.overall_confidence
    for domain in intel.domains:
        resume.domain_records.append(
            ResumeDomain(domain_name=domain, confidence=conf)
        )
