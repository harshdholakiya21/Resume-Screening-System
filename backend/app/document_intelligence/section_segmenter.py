"""
Section segmentation — structure-aware document regions with boundary confidence.

Replaces naive line bucketing: enforces header/contact isolation and rejects
skills sublabels as false section breaks.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

from app.ai_engine.resume_intelligence.section_parser import lines_from_text
from app.document_intelligence.header_detector import (
    detect_header_block,
    is_contact_line,
    parse_contact_block,
    strip_contact_lines_from_section,
)
from app.document_intelligence.layout_analyzer import LayoutReport, analyze_layout
from app.document_intelligence.section_classifier import classify_line
from app.document_intelligence.types import DocumentStructure, SectionSegment
from app.utils.entity_cleanup import ResumeDomainHint, detect_resume_domain

logger = logging.getLogger(__name__)

# Body sections that must not contain raw contact rows
_SANITIZE_SECTIONS = frozenset({"experience", "projects", "education", "skills"})


def segment_document(
    text: str,
    domain_hint: Optional[ResumeDomainHint] = None,
) -> DocumentStructure:
    """
    Main entry: plain text → DocumentStructure with bounded sections.

    Pipeline:
      lines → layout features → header detection → section boundaries → sanitize
    """
    hint = domain_hint or detect_resume_domain(text)
    lines = lines_from_text(text)
    layout: LayoutReport = analyze_layout(lines)
    layout_by_index = {ll.index: ll for ll in layout.lines}

    structure = DocumentStructure(domain_primary=hint.primary)
    structure.layout_hints = layout.to_hints()

    if not lines:
        return structure

    # Pass 1: find section boundary line indices
    boundaries: List[Tuple[int, str, float, str]] = []
    rejected: List[str] = []

    for i, line in enumerate(lines):
        ll = layout_by_index.get(i)
        key, conf, reason = classify_line(
            line,
            layout=ll,
            domain_primary=hint.primary,
        )
        if reason == "skills_sublabel_not_section":
            rejected.append(line.strip())
            continue
        if key:
            boundaries.append((i, key, conf, reason))
            logger.debug(
                "Section boundary L%d: %s (%.2f) %s",
                i + 1,
                key,
                conf,
                reason,
            )

    first_section_line = boundaries[0][0] if boundaries else len(lines)
    structure.header_block = detect_header_block(lines, first_section_line)
    structure.contact = parse_contact_block(
        structure.header_block.lines,
        text,
    )

    # Pass 2: slice text between boundaries
    segments: List[SectionSegment] = []
    section_buckets: Dict[str, List[str]] = {"header": list(structure.header_block.lines)}

    slice_points = [(0, "header", 0.8, "pre_section")] + boundaries
    for idx, (start, key, conf, reason) in enumerate(slice_points):
        if idx + 1 < len(slice_points):
            end = slice_points[idx + 1][0]
        else:
            end = len(lines)

        if key == "header":
            continue

        body_lines = [lines[j] for j in range(start + 1, end)]
        body_text = "\n".join(body_lines).strip()

        if key in _SANITIZE_SECTIONS and body_text:
            body_text, stripped = strip_contact_lines_from_section(body_text)
            rejected.extend(stripped)

        seg = SectionSegment(
            key=key,
            text=body_text,
            start_line=start + 1,
            end_line=end,
            confidence=conf,
            boundary_reason=reason,
        )
        segments.append(seg)
        section_buckets.setdefault(key, []).append(body_text)

    # Merge duplicate section keys (experience + internship)
    structure.sections = {
        k: "\n\n".join(parts).strip()
        for k, parts in section_buckets.items()
        if parts and (k != "header" or parts)
    }
    # Header text stored separately; body sections exclude identity block
    if "header" in structure.sections and len(structure.sections) > 1:
        del structure.sections["header"]

    structure.segments = segments
    structure.rejected_section_candidates = rejected

    # Contact region as explicit slice (subset of header for audit)
    contact_lines = [ln for ln in structure.header_block.lines if is_contact_line(ln)]
    if contact_lines:
        structure.sections["contact"] = "\n".join(contact_lines)

    logger.info(
        "Document segmented: domain=%s sections=%s rejected_labels=%d",
        hint.primary,
        list(structure.sections.keys()),
        len(rejected),
    )
    return structure


def sections_dict_for_engine(structure: DocumentStructure) -> Dict[str, str]:
    """Legacy-compatible sections map for extractors."""
    return dict(structure.sections)
