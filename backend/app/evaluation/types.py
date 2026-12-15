"""
Evaluation types — ground truth profiles and benchmark aggregates.

Designed for batch runs over the structured 54k resume CSV dataset and
future continuous quality monitoring in production.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class GroundTruthProfile:
    """Single person ground truth from structured dataset CSVs."""

    person_id: str
    full_name: Optional[str] = None
    email: Optional[str] = None
    skills: List[str] = field(default_factory=list)
    education: List[Dict[str, Any]] = field(default_factory=list)
    experience: List[Dict[str, Any]] = field(default_factory=list)
    projects: List[Dict[str, Any]] = field(default_factory=list)
    certifications: List[Dict[str, Any]] = field(default_factory=list)
    achievements: List[Dict[str, Any]] = field(default_factory=list)
    domains: List[str] = field(default_factory=list)
    abilities: List[str] = field(default_factory=list)
    resume_text: Optional[str] = None


@dataclass
class SectionMetrics:
    """Precision / recall / F1 for one extraction section."""

    section: str
    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0
    support_truth: int = 0
    support_pred: int = 0
    coverage: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "section": self.section,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1": round(self.f1, 4),
            "support_truth": self.support_truth,
            "support_pred": self.support_pred,
            "coverage": round(self.coverage, 4),
        }


@dataclass
class PersonComparisonResult:
    """Per-resume parser vs ground truth."""

    person_id: str
    section_metrics: Dict[str, SectionMetrics] = field(default_factory=dict)
    normalization_accuracy: float = 0.0
    ontology_match_accuracy: float = 0.0
    failures: Dict[str, List[str]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "person_id": self.person_id,
            "sections": {k: v.to_dict() for k, v in self.section_metrics.items()},
            "normalization_accuracy": round(self.normalization_accuracy, 4),
            "ontology_match_accuracy": round(self.ontology_match_accuracy, 4),
            "failures": self.failures,
        }


@dataclass
class BenchmarkReport:
    """Aggregate recruiter-grade parser quality report."""

    dataset_path: str
    samples_evaluated: int = 0
    samples_failed: int = 0
    engine_version: str = ""
    aggregate_sections: Dict[str, SectionMetrics] = field(default_factory=dict)
    mean_normalization_accuracy: float = 0.0
    mean_ontology_match_accuracy: float = 0.0
    failure_analytics: Dict[str, int] = field(default_factory=dict)
    person_results: List[PersonComparisonResult] = field(default_factory=list)
    domain_breakdown: Dict[str, Dict[str, float]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dataset_path": self.dataset_path,
            "samples_evaluated": self.samples_evaluated,
            "samples_failed": self.samples_failed,
            "engine_version": self.engine_version,
            "aggregate_sections": {
                k: v.to_dict() for k, v in self.aggregate_sections.items()
            },
            "mean_normalization_accuracy": round(self.mean_normalization_accuracy, 4),
            "mean_ontology_match_accuracy": round(self.mean_ontology_match_accuracy, 4),
            "failure_analytics": self.failure_analytics,
            "domain_breakdown": self.domain_breakdown,
            "person_results": [p.to_dict() for p in self.person_results[:50]],
        }
