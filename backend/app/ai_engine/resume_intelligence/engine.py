"""
Resume Intelligence Engine — main orchestration pipeline.
"""

from __future__ import annotations

import logging
from typing import Dict

from app.ai_engine.resume_intelligence.confidence import combine_scores, score_inference
from app.ai_engine.resume_intelligence.extractors import (
    extract_achievements,
    extract_certifications,
    extract_coding_profiles,
    extract_education,
    extract_experience,
    extract_personal_info,
    extract_projects,
    extract_soft_skills_list,
    infer_domains,
)
from app.ai_engine.resume_intelligence.models import (
    CodingProfile,
    ExtractionMeta,
    ResumeIntelligenceResult,
)
from app.ai_engine.resume_intelligence.section_parser import merge_section_text
from app.document_intelligence import analyze_document_structure, apply_ownership_to_skills
from app.ai_engine.resume_intelligence.ontology_pipeline import extract_skills_with_ontology
from app.ai_engine.resume_intelligence.post_processor import refine_intelligence_result
from app.ai_engine.resume_intelligence.spacy_nlp import spacy_available
from app.ontology.service import is_ontology_ready
from app.utils.skill_categories import all_categorized_skills
from app.utils.entity_cleanup import cleanup_section_block
from app.utils.text_cleaner import preprocess_resume_text

logger = logging.getLogger(__name__)


class ResumeIntelligenceEngine:
    """Deep structured resume understanding for AI screening workflows."""

    VERSION = "3.1"

    def extract(self, text: str) -> ResumeIntelligenceResult:
        if not text or not text.strip():
            return ResumeIntelligenceResult()

        text, preprocess_report = preprocess_resume_text(text)

        doc_structure = analyze_document_structure(
            text,
            domain_hint=preprocess_report.domain_hint,
        )
        sections: Dict[str, str] = doc_structure.sections
        header_lines = (
            doc_structure.header_block.lines
            if doc_structure.header_block
            else []
        )
        all_skills_vocab = all_categorized_skills()

        personal = extract_personal_info(text, header_lines, sections)
        if doc_structure.contact:
            c = doc_structure.contact
            if c.full_name:
                personal.full_name = c.full_name
            if c.email:
                personal.email = c.email
            if c.phone:
                personal.phone = c.phone
            if c.linkedin:
                personal.linkedin = c.linkedin
            if c.github:
                personal.github = c.github
            if c.portfolio:
                personal.portfolio = c.portfolio
            if c.location:
                personal.location = c.location
            if c.headline:
                personal.headline = c.headline
        if preprocess_report.repaired_email and not personal.email:
            personal.email = preprocess_report.repaired_email

        # Section fallbacks — many resumes use non-standard headers or glued PDF text.
        # NOTE: education intentionally does NOT fall back to `text` — scanning the
        # entire document when no education section is detected produces garbage
        # (e.g. the professional summary gets mis-parsed as a degree line).
        edu_text = cleanup_section_block(
            "education", merge_section_text(sections, "education") or ""
        )
        # Experience may also fall back to the full text on single-section resumes,
        # but cap it to avoid runaway extraction.
        exp_text = cleanup_section_block(
            "experience", merge_section_text(sections, "experience") or ""
        ) or text[:3000]
        skills_text = cleanup_section_block(
            "skills", merge_section_text(sections, "skills") or ""
        ) or text
        proj_text = cleanup_section_block(
            "projects", merge_section_text(sections, "projects") or ""
        )

        education = extract_education(edu_text)
        experience = extract_experience(exp_text, all_skills_vocab)
        projects = extract_projects(proj_text, all_skills_vocab) if proj_text else []
        certifications = extract_certifications(
            merge_section_text(sections, "certifications"), all_skills_vocab
        )
        achievements = extract_achievements(
            merge_section_text(sections, "achievements")
        )
        coding_profiles = extract_coding_profiles(text)
        if doc_structure.contact and doc_structure.contact.leetcode:
            coding_profiles.append(
                CodingProfile(
                    platform="leetcode",
                    url=doc_structure.contact.leetcode,
                    confidence=0.92,
                )
            )
        skills, ontology_report = extract_skills_with_ontology(
            text,
            skills_text,
            candidate_name=personal.full_name,
            domain_hint=preprocess_report.domain_hint,
        )
        skills = apply_ownership_to_skills(skills, doc_structure)
        soft_skills = extract_soft_skills_list(skills)
        domains = infer_domains(skills, text)
        summary = sections.get("summary") or None

        # If sections were not detected, summary often lives in header block
        if not summary and sections.get("header"):
            header_body = sections["header"]
            if len(header_body) > 80:
                summary = header_body[:1200]

        section_coverage = {
            "experience": bool(merge_section_text(sections, "experience")),
            "education": bool(merge_section_text(sections, "education")),
            "skills": bool(merge_section_text(sections, "skills")),
            "projects": bool(merge_section_text(sections, "projects")),
            "certifications": bool(merge_section_text(sections, "certifications")),
            "achievements": bool(merge_section_text(sections, "achievements")),
        }
        covered = sum(section_coverage.values())
        overall = combine_scores(
            personal.confidence,
            score_inference(covered, 5),
            score_inference(len(skills.flat_list()), 10),
        )

        all_ontology_matches = (
            ontology_report.direct_matches + ontology_report.inferred_matches
        )
        ontology_confidence = (
            sum(m.confidence for m in all_ontology_matches) / len(all_ontology_matches)
            if all_ontology_matches
            else 0.0
        )
        meta = ExtractionMeta(
            engine_version=self.VERSION,
            spacy_enabled=spacy_available(),
            overall_confidence=overall,
            section_coverage=section_coverage,
            ontology_enabled=is_ontology_ready(),
            ontology_confidence=ontology_confidence,
            canonical_skill_count=ontology_report.canonical_skill_count,
            inferred_skill_count=ontology_report.inferred_skill_count,
        )

        result = ResumeIntelligenceResult(
            personal_info=personal,
            education=education,
            experience=experience,
            projects=projects,
            skills=skills,
            certifications=certifications,
            achievements=achievements,
            coding_profiles=coding_profiles,
            soft_skills=soft_skills,
            domains=domains,
            summary=summary,
            extraction_meta=meta,
            ontology_intelligence={
                **ontology_report.to_dict(),
                "preprocessing": preprocess_report.to_dict(),
                "document_structure": doc_structure.to_audit_dict(),
            },
        )

        # NLP post-processing: skill validation, dedupe, email repair, section confidence
        result = refine_intelligence_result(result)

        # Grounded OpenAI pass — recover missed jobs/degrees from verbatim text only
        try:
            from app.ai_engine.extraction_llm import enrich_extraction_with_llm
            from app.config import get_settings

            if get_settings().llm_extraction_enabled:
                result = enrich_extraction_with_llm(result, text)
        except Exception as exc:
            logger.warning("LLM extraction enrich skipped: %s", exc)

        logger.info(
            "Resume intelligence v%s: skills=%d domains=%d exp=%d edu=%d sections=%s",
            self.VERSION,
            len(skills.flat_list()),
            len(domains),
            len(experience),
            len(education),
            section_coverage,
        )
        return result
