"""
Build CandidateProfile from Resume ORM + extracted_details JSONB.
"""

from __future__ import annotations

from typing import List, Optional

from app.ai_engine.matching.domain_routing import build_candidate_domain_context
from app.ai_engine.matching.types import CandidateProfile
from app.ai_engine.matching.semantic_matcher import SemanticMatcher
from app.models.resume import Resume


def build_candidate_profile(resume: Resume) -> CandidateProfile:
    """Hydrate matching profile from denormalized + intelligence snapshot."""
    details = resume.extracted_details or {}
    ont = details.get("ontology_intelligence") or {}
    personal = details.get("personal_info") or {}

    direct = [
        m.get("canonical_name", "")
        for m in ont.get("direct_matches", [])
        if m.get("canonical_name")
    ]
    inferred = [
        m.get("canonical_name", "")
        for m in ont.get("inferred_matches", [])
        if m.get("canonical_name")
    ]

    all_skills = list(resume.extracted_skills or [])
    if not all_skills and details.get("skills_flat"):
        all_skills = details["skills_flat"]
    if not direct:
        direct = all_skills

    education_titles: List[str] = []
    for edu in details.get("education", []) or []:
        for key in ("degree", "college", "university", "specialization"):
            if edu.get(key):
                education_titles.append(str(edu[key]))

    certifications: List[str] = []
    for cert in details.get("certifications", []) or []:
        if cert.get("title"):
            certifications.append(cert["title"])

    project_tech: List[str] = []
    for proj in details.get("projects", []) or []:
        project_tech.extend(proj.get("technologies") or [])
        if proj.get("name"):
            project_tech.append(str(proj["name"]))

    experience_titles: List[str] = []
    experience_tech: List[str] = []
    for exp in details.get("experience", []) or []:
        for key in ("role", "title", "position", "company_name", "company"):
            if exp.get(key):
                experience_titles.append(str(exp[key]))
        experience_tech.extend(exp.get("technologies") or [])
        for resp in (exp.get("responsibilities") or [])[:5]:
            if isinstance(resp, str) and len(resp) > 3:
                experience_titles.append(resp[:120])

    soft_skills: List[str] = []
    skills_block = details.get("skills") or {}
    if isinstance(skills_block, dict):
        for cat in ("soft", "soft_skills", "interpersonal"):
            for s in skills_block.get(cat) or []:
                if s:
                    soft_skills.append(str(s))
    for s in details.get("soft_skills") or []:
        if s:
            soft_skills.append(str(s))

    meta = details.get("extraction_meta") or {}
    exp_records = details.get("experience", []) or []
    exp_years = SemanticMatcher.estimate_experience_years(exp_records)

    combined_tech = list(
        dict.fromkeys(
            project_tech
            + experience_tech
            + direct
            + inferred
            + all_skills
        )
    )

    domain_ctx = build_candidate_domain_context(
        extracted_domains=list(resume.domains or details.get("domains") or []),
        resume_text=resume.resume_text or resume.raw_text or "",
        skills=combined_tech,
        experience_titles=experience_titles,
        summary=details.get("summary") or personal.get("summary"),
    )

    return CandidateProfile(
        resume_id=resume.id,
        candidate_name=resume.candidate_name,
        canonical_skills=direct,
        inferred_skills=inferred,
        all_skills=list(dict.fromkeys(direct + inferred + all_skills + soft_skills)),
        domains=list(resume.domains or details.get("domains") or []),
        domain_context=domain_ctx.to_dict(),
        primary_domain_family=domain_ctx.primary_family,
        domain_confidence=domain_ctx.primary_confidence,
        experience_years=exp_years,
        education_titles=education_titles,
        certifications=certifications,
        project_technologies=project_tech,
        experience_titles=experience_titles,
        experience_technologies=experience_tech,
        soft_skills=soft_skills,
        headline=personal.get("headline") or personal.get("title"),
        summary=details.get("summary") or personal.get("summary"),
        ontology_confidence=float(meta.get("overall_confidence") or meta.get("ontology_confidence") or 0.0),
    )
