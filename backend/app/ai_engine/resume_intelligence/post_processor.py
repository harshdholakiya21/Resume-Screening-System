"""
NLP post-processing — final quality pass on ResumeIntelligenceResult.

Runs after all section extractors; applies normalization, deduplication,
per-section confidence, and debug logging without changing API schema shape.
"""

from __future__ import annotations

import logging
from typing import List, Optional

from app.ai_engine.resume_intelligence.confidence import combine_scores, score_inference, score_section_context
from app.ai_engine.resume_intelligence.models import (
    CategorizedSkills,
    EducationRecord,
    ExperienceRecord,
    PersonalInfo,
    ProjectRecord,
    ResumeIntelligenceResult,
)
from app.ai_engine.resume_intelligence.normalization import (
    clean_email,
    deduplicate_entities,
    education_dedupe_key,
    experience_dedupe_key,
    filter_responsibilities,
    normalize_skill,
    normalize_skills_list,
    project_dedupe_key,
    reject_name_as_skill,
)
from app.ai_engine.resume_intelligence.normalization import _is_valid_skill_token
from app.utils.entity_cleanup import is_section_label_token
from app.utils.skill_categories import SKILL_CATEGORIES, skills_by_length

logger = logging.getLogger(__name__)

MIN_SECTION_CONFIDENCE = 0.35
MIN_SKILL_CONFIDENCE_DISPLAY = 0.4  # used by frontend via meta


def refine_intelligence_result(result: ResumeIntelligenceResult) -> ResumeIntelligenceResult:
    """Apply production-grade cleanup to full extraction result."""
    candidate_name = result.personal_info.full_name

    result.personal_info = _refine_personal(result.personal_info, result)
    result.skills = _refine_skills(
        result.skills,
        candidate_name,
        ontology_enabled=result.extraction_meta.ontology_enabled,
    )
    result.education = _refine_education(result.education)
    result.experience = _refine_experience(result.experience, candidate_name)
    result.projects = _refine_projects(result.projects, candidate_name)
    result.soft_skills = normalize_skills_list(result.soft_skills)
    result.extraction_meta = _build_section_confidence(result)
    result.extraction_meta.overall_confidence = combine_scores(
        result.personal_info.confidence,
        result.extraction_meta.skills_confidence,
        result.extraction_meta.experience_confidence,
        result.extraction_meta.education_confidence,
    )

    logger.info(
        "Post-process: skills=%d edu=%d exp=%d proj=%d overall_conf=%.2f",
        len(result.skills.flat_list()),
        len(result.education),
        len(result.experience),
        len(result.projects),
        result.extraction_meta.overall_confidence,
    )
    return result


def _refine_personal(personal: PersonalInfo, result: ResumeIntelligenceResult) -> PersonalInfo:
    full_text = result.summary or ""
    if personal.email:
        cleaned = clean_email(personal.email) or clean_email(full_text)
        if cleaned and cleaned != personal.email:
            logger.debug("Email normalized: %s -> %s", personal.email, cleaned)
            personal.email = cleaned
    return personal


def _refine_skills(
    skills: CategorizedSkills,
    candidate_name: Optional[str],
    ontology_enabled: bool = False,
) -> CategorizedSkills:
    refined = CategorizedSkills()
    rejected: List[str] = []

    for category in SKILL_CATEGORIES:
        raw_list: List[str] = getattr(skills, category, []) or []
        cleaned: List[str] = []
        for raw in raw_list:
            if is_section_label_token(raw):
                rejected.append(raw)
                continue
            if ontology_enabled:
                # Preserve canonical MIND names (e.g. React, PostgreSQL)
                token = str(raw).strip()
                if not token or not _is_valid_skill_token(token.lower(), raw_context=raw):
                    rejected.append(raw)
                    continue
                if reject_name_as_skill(token.lower(), candidate_name):
                    rejected.append(raw)
                    logger.debug("Rejected skill (name overlap): %s", raw)
                    continue
                cleaned.append(token)
            else:
                norm = normalize_skill(raw)
                if not norm:
                    rejected.append(raw)
                    continue
                if reject_name_as_skill(norm, candidate_name):
                    rejected.append(raw)
                    logger.debug("Rejected skill (name overlap): %s", raw)
                    continue
                cleaned.append(norm)
        setattr(
            refined,
            category,
            cleaned if ontology_enabled else normalize_skills_list(cleaned),
        )

    if rejected:
        logger.debug("Rejected skills (%d): %s", len(rejected), ", ".join(rejected[:20]))

    # Keep engineering bucket distinct (aerospace/mechanical tools)
    if not refined.engineering:
        refined.engineering = []
    return refined


def _refine_education(records: List[EducationRecord]) -> List[EducationRecord]:
    for edu in records:
        if edu.degree:
            edu.degree = edu.degree.strip()
        inst = edu.university or edu.college
        if inst:
            inst = inst.strip()
            if edu.university:
                edu.university = inst
            else:
                edu.college = inst
    deduped = deduplicate_entities(records, education_dedupe_key)
    logger.debug("Education dedupe: %d -> %d", len(records), len(deduped))
    return deduped[:10]


def _refine_experience(
    records: List[ExperienceRecord],
    candidate_name: Optional[str],
) -> List[ExperienceRecord]:
    out: List[ExperienceRecord] = []
    for exp in records:
        exp.role = _clean_role_company_line(exp.role, candidate_name)
        exp.company_name = _clean_role_company_line(exp.company_name, candidate_name)
        if exp.role and exp.company_name and exp.role.lower() == exp.company_name.lower():
            exp.company_name = None
        exp.responsibilities = filter_responsibilities(exp.responsibilities)
        exp.technologies = normalize_skills_list(exp.technologies)
        if exp.technologies:
            exp.technologies = [
                t for t in exp.technologies
                if not reject_name_as_skill(t, candidate_name)
            ]
        if not exp.role and not exp.company_name and not exp.responsibilities:
            continue
        out.append(exp)
    deduped = deduplicate_entities(out, experience_dedupe_key)
    return deduped[:20]


def _refine_projects(
    records: List[ProjectRecord],
    candidate_name: Optional[str],
) -> List[ProjectRecord]:
    out: List[ProjectRecord] = []
    for proj in records:
        proj.project_name = _clean_role_company_line(proj.project_name, candidate_name)
        if proj.description:
            proj.description = proj.description.strip()[:2000]
        proj.technologies = normalize_skills_list(proj.technologies)
        proj.technologies = [
            t for t in proj.technologies
            if not reject_name_as_skill(t, candidate_name)
        ]
        if not proj.project_name and not proj.description:
            continue
        out.append(proj)
    return deduplicate_entities(out, project_dedupe_key)[:15]


def _clean_role_company_line(value: Optional[str], candidate_name: Optional[str]) -> Optional[str]:
    if not value:
        return None
    v = value.strip()
    if len(v) < 2 or len(v) > 120:
        return None
    from app.ai_engine.resume_intelligence.normalization import is_section_header_line

    if is_section_header_line(v):
        return None
    if candidate_name and v.lower() == candidate_name.lower():
        return None
    return v


def _build_section_confidence(result: ResumeIntelligenceResult) -> object:
    meta = result.extraction_meta
    meta.skills_confidence = combine_scores(
        score_section_context(bool(result.skills.flat_list())),
        score_inference(min(len(result.skills.flat_list()), 8), 8),
    )
    meta.experience_confidence = combine_scores(
        score_section_context(bool(result.experience)),
        score_inference(len(result.experience), 4),
    )
    meta.education_confidence = combine_scores(
        score_section_context(bool(result.education)),
        score_inference(len(result.education), 3),
    )
    meta.projects_confidence = combine_scores(
        score_section_context(bool(result.projects)),
        score_inference(len(result.projects), 3),
    )
    return meta
