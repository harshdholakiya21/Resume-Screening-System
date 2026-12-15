"""
MIND Tech Ontology — typed records for in-memory intelligence.

Designed for future semantic search: each record carries rich metadata
without requiring DB round-trips during resume extraction.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class OntologySkillRecord:
    """Canonical skill node from __aggregated_skills.json."""

    name: str
    synonyms: tuple[str, ...] = ()
    skill_types: tuple[str, ...] = ()
    technical_domains: tuple[str, ...] = ()
    implied_skills: tuple[str, ...] = ()
    implied_concepts: tuple[str, ...] = ()
    conceptual_aspects: tuple[str, ...] = ()
    supported_languages: tuple[str, ...] = ()
    frameworks_tools: tuple[str, ...] = ()
    application_domains: tuple[str, ...] = ()
    raw: Dict[str, Any] = field(default_factory=dict, compare=False)

    def to_master_skill_row(self) -> Dict[str, Any]:
        """Shape for PostgreSQL master_skills bulk insert."""
        return {
            "canonical_name": self.name,
            "aliases": list(self.synonyms),
            "skill_types": list(self.skill_types),
            "technical_domains": list(self.technical_domains),
            "implied_skills": list(self.implied_skills),
            "conceptual_aspects": list(self.conceptual_aspects),
            "source": "mind_ontology",
            "metadata_json": self.raw,
        }


@dataclass(frozen=True)
class OntologyConceptRecord:
    """Concept node from __aggregated_concepts.json."""

    name: str
    synonyms: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()


@dataclass
class ResolvedSkill:
    """A skill matched or inferred during extraction."""

    canonical_name: str
    matched_alias: str
    confidence: float
    source: str  # direct | inferred | vocabulary
    skill_types: List[str] = field(default_factory=list)
    technical_domains: List[str] = field(default_factory=list)
    implied_from: Optional[str] = None
    category: Optional[str] = None  # recruiter bucket: frontend, backend, ...

    def to_dict(self) -> Dict[str, Any]:
        return {
            "canonical_name": self.canonical_name,
            "matched_alias": self.matched_alias,
            "confidence": round(self.confidence, 3),
            "source": self.source,
            "skill_types": self.skill_types,
            "technical_domains": self.technical_domains,
            "implied_from": self.implied_from,
            "category": self.category,
        }


@dataclass
class OntologyExtractionReport:
    """Audit trail for recruiter analytics and debugging."""

    direct_matches: List[ResolvedSkill] = field(default_factory=list)
    inferred_matches: List[ResolvedSkill] = field(default_factory=list)
    rejected_tokens: List[str] = field(default_factory=list)
    normalization_log: List[str] = field(default_factory=list)
    # Skills suppressed by domain-aware inference guard (e.g. frontend on aerospace)
    suppressed_inferences: List[str] = field(default_factory=list)
    canonical_skill_count: int = 0
    inferred_skill_count: int = 0
    ontology_version: str = "mind_1.0"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ontology_version": self.ontology_version,
            "canonical_skill_count": self.canonical_skill_count,
            "inferred_skill_count": self.inferred_skill_count,
            "direct_matches": [m.to_dict() for m in self.direct_matches],
            "inferred_matches": [m.to_dict() for m in self.inferred_matches],
            "rejected_tokens": self.rejected_tokens[:100],
            "normalization_log": self.normalization_log[:50],
            "suppressed_inferences": self.suppressed_inferences[:50],
        }
