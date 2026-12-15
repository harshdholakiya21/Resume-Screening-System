"""
Structure-aware document types — sections, boundaries, ownership audit.

Designed for future OCR / multi-column / layout-ML extensions without API breaks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


# Canonical resume regions (order reflects typical document flow)
REGION_KEYS = (
    "header",
    "contact",
    "summary",
    "experience",
    "education",
    "projects",
    "skills",
    "certifications",
    "achievements",
)


@dataclass
class SectionSegment:
    """A bounded document region with confidence and line span."""

    key: str
    text: str
    start_line: int = 0
    end_line: int = 0
    confidence: float = 0.0
    boundary_reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "confidence": round(self.confidence, 3),
            "start_line": self.start_line,
            "end_line": self.end_line,
            "boundary_reason": self.boundary_reason,
            "char_count": len(self.text),
        }


@dataclass
class HeaderBlock:
    """Candidate identity block — isolated from body sections."""

    lines: List[str] = field(default_factory=list)
    start_line: int = 0
    end_line: int = 0
    confidence: float = 0.0

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@dataclass
class ContactInfo:
    """Parsed contact entities from header/contact region."""

    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    leetcode: Optional[str] = None
    portfolio: Optional[str] = None
    location: Optional[str] = None
    full_name: Optional[str] = None
    headline: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "email": self.email,
            "phone": self.phone,
            "linkedin": self.linkedin,
            "github": self.github,
            "leetcode": self.leetcode,
            "portfolio": self.portfolio,
            "location": self.location,
            "full_name": self.full_name,
            "headline": self.headline,
        }


@dataclass
class OwnershipDecision:
    """Audit record when a skill is deduplicated across categories."""

    skill: str
    kept_category: str
    removed_from: List[str] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill": self.skill,
            "kept_category": self.kept_category,
            "removed_from": self.removed_from,
            "reason": self.reason,
        }


@dataclass
class DocumentStructure:
    """
    Full structure-aware parse of a resume document.

    `sections` maps region key → text (compatible with legacy split_sections).
    """

    sections: Dict[str, str] = field(default_factory=dict)
    segments: List[SectionSegment] = field(default_factory=list)
    header_block: Optional[HeaderBlock] = None
    contact: Optional[ContactInfo] = None
    domain_primary: str = "general"
    rejected_section_candidates: List[str] = field(default_factory=list)
    ownership_decisions: List[OwnershipDecision] = field(default_factory=list)
    layout_hints: Dict[str, Any] = field(default_factory=dict)

    def section_confidence(self) -> Dict[str, float]:
        return {s.key: s.confidence for s in self.segments}

    def to_audit_dict(self) -> Dict[str, Any]:
        return {
            "domain_primary": self.domain_primary,
            "segments": [s.to_dict() for s in self.segments],
            "section_confidence": self.section_confidence(),
            "rejected_section_candidates": self.rejected_section_candidates[:30],
            "ownership_decisions": [d.to_dict() for d in self.ownership_decisions[:40]],
            "layout_hints": self.layout_hints,
            "contact": self.contact.to_dict() if self.contact else {},
            "header_lines": len(self.header_block.lines) if self.header_block else 0,
        }
