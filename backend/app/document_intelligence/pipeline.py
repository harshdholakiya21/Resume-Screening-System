"""
Structure-aware document intelligence pipeline.

Orchestrates layout → segmentation → contact → ownership (post-extraction).

Compatible with ResumeIntelligenceEngine v3+; audit JSON nested under
ontology_intelligence.document_structure for API/frontend panels.
"""

from __future__ import annotations

import logging
from typing import Optional, Tuple

from app.ai_engine.resume_intelligence.models import CategorizedSkills
from app.document_intelligence.entity_owner import apply_skill_ownership
from app.document_intelligence.section_segmenter import segment_document
from app.document_intelligence.types import DocumentStructure
from app.utils.entity_cleanup import ResumeDomainHint

logger = logging.getLogger(__name__)


def analyze_document_structure(
    text: str,
    domain_hint: Optional[ResumeDomainHint] = None,
) -> DocumentStructure:
    """Run full structure analysis (no entity extraction)."""
    return segment_document(text, domain_hint=domain_hint)


def apply_ownership_to_skills(
    skills: CategorizedSkills,
    structure: DocumentStructure,
) -> CategorizedSkills:
    """Dedupe categorized skills and attach audit to structure."""
    owned, decisions = apply_skill_ownership(skills)
    structure.ownership_decisions = decisions
    if decisions:
        logger.info(
            "Ownership resolved %d duplicate skill placements",
            len(decisions),
        )
    return owned
