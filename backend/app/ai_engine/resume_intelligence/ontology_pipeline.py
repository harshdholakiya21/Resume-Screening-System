"""
Ontology-driven skill extraction — replaces regex vocabulary as primary matcher.

Pipeline:
  Resume text → section candidates + n-gram scan → ontology normalize
  → canonical mapping → implied inference → categorized buckets
"""

from __future__ import annotations

import logging
from typing import List, Optional

from app.ai_engine.resume_intelligence.extractors import classify_skills
from app.ai_engine.resume_intelligence.models import CategorizedSkills
from app.ai_engine.resume_intelligence.normalization import clean_section_text
from app.ontology.service import OntologyService, is_ontology_ready
from app.ontology.types import OntologyExtractionReport
from app.utils.entity_cleanup import (
    ResumeDomainHint,
    cleanup_section_block,
    detect_resume_domain,
    expand_label_lines_to_skills,
)
from app.utils.skill_categories import SKILL_CATEGORIES, skills_by_length

logger = logging.getLogger(__name__)


def extract_skills_with_ontology(
    full_text: str,
    skills_section: str,
    candidate_name: Optional[str] = None,
    domain_hint: Optional[ResumeDomainHint] = None,
) -> tuple[CategorizedSkills, OntologyExtractionReport]:
    """
    Primary skill extractor using MIND ontology; falls back to legacy vocabulary
    if cache is unavailable (e.g. unit tests without lifespan).
    """
    skills_section = cleanup_section_block("skills", clean_section_text(skills_section))
    hint = domain_hint or detect_resume_domain(full_text)

    # Expand "Category: skill1, skill2" lines into plain skill tokens so that
    # section labels never reach ontology as candidates.
    if skills_section:
        raw_lines = [ln for ln in skills_section.splitlines() if ln.strip()]
        expanded, from_labels = expand_label_lines_to_skills(raw_lines)
        if from_labels:
            logger.info(
                "Skills section: expanded %d tokens from %d label lines",
                len(from_labels),
                sum(1 for ln in raw_lines if ":" in ln),
            )
            # Replace skills_section text with expanded plain lines for scanning
            skills_section = "\n".join(expanded)

    if not is_ontology_ready():
        logger.warning("Ontology cache not ready — using legacy classify_skills")
        legacy = classify_skills(full_text, skills_section)
        report = OntologyExtractionReport()
        report.rejected_tokens = ["ontology_unavailable"]
        return legacy, report

    # Legacy vocab scan supplements ontology for niche engineering acronyms
    legacy_tokens = _legacy_vocab_hits(full_text, skills_section)

    service = OntologyService()
    buckets, report = service.extract_from_resume_text(
        full_text=full_text,
        skills_section=skills_section,
        candidate_name=candidate_name,
        legacy_vocab_tokens=legacy_tokens,
        domain_hint=hint,
    )

    result = CategorizedSkills()
    for category in SKILL_CATEGORIES:
        if category == "engineering":
            continue
        items = buckets.get(category, [])
        setattr(result, category, items)

    # Engineering bucket from ontology (CATIA, CFD, FEA) — not a copy of tools
    result.engineering = buckets.get("engineering", [])
    return result, report


def _legacy_vocab_hits(full_text: str, skills_section: str) -> List[str]:
    """Collect legacy vocabulary matches as supplemental candidates for ontology resolve."""
    scan_lower = f"{skills_section}\n{full_text}".lower()
    tokens: List[str] = []
    for category in SKILL_CATEGORIES:
        if category == "engineering":
            continue
        for skill in skills_by_length(category):
            if skill in scan_lower:
                tokens.append(skill)
    return tokens
