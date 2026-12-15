"""
Compare parser output against structured dataset ground truth.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Set

from app.ai_engine.resume_intelligence.models import ResumeIntelligenceResult
from app.evaluation.metrics import (
    build_section_metrics,
    normalization_accuracy,
    normalize_token_set,
)
from app.evaluation.types import GroundTruthProfile, PersonComparisonResult, SectionMetrics
from app.ontology.normalizer import OntologyNormalizer
from app.ontology.service import get_ontology_cache, is_ontology_ready

logger = logging.getLogger(__name__)


def _education_truth_tokens(profile: GroundTruthProfile) -> Set[str]:
    tokens: Set[str] = set()
    for edu in profile.education:
        for v in (edu.get("degree"), edu.get("institution")):
            if v:
                tokens.add(str(v).lower())
    return tokens


def _education_pred_tokens(result: ResumeIntelligenceResult) -> Set[str]:
    tokens: Set[str] = set()
    for edu in result.education:
        for v in (edu.degree, edu.college, edu.university, edu.specialization):
            if v:
                tokens.add(str(v).lower())
    return tokens


def _experience_truth_tokens(profile: GroundTruthProfile) -> Set[str]:
    tokens: Set[str] = set()
    for exp in profile.experience:
        for v in (exp.get("company"), exp.get("role")):
            if v:
                tokens.add(str(v).lower())
    return tokens


def _experience_pred_tokens(result: ResumeIntelligenceResult) -> Set[str]:
    tokens: Set[str] = set()
    for exp in result.experience:
        for v in (exp.company_name, exp.role):
            if v:
                tokens.add(str(v).lower())
    return tokens


def compare_profile(
    truth: GroundTruthProfile,
    predicted: ResumeIntelligenceResult,
) -> PersonComparisonResult:
    """
    Section-by-section comparison: skills, education, experience, domains, etc.
    """
    out = PersonComparisonResult(person_id=truth.person_id)

    pred_skills = predicted.skills.flat_list() + list(predicted.soft_skills)
    out.section_metrics["skills"] = build_section_metrics(
        "skills", truth.skills, pred_skills
    )

    out.section_metrics["education"] = build_section_metrics(
        "education",
        _education_truth_tokens(truth),
        _education_pred_tokens(predicted),
    )

    out.section_metrics["experience"] = build_section_metrics(
        "experience",
        _experience_truth_tokens(truth),
        _experience_pred_tokens(predicted),
    )

    truth_domains = normalize_token_set(truth.domains + truth.abilities)
    out.section_metrics["domains"] = build_section_metrics(
        "domains", truth_domains, predicted.domains
    )

    truth_certs = [
        c.get("title", "") for c in truth.certifications if c.get("title")
    ]
    pred_certs = [c.title for c in predicted.certifications if c.title]
    out.section_metrics["certifications"] = build_section_metrics(
        "certifications", truth_certs, pred_certs
    )

    truth_ach = [a.get("title", "") for a in truth.achievements if a.get("title")]
    pred_ach = [a.title for a in predicted.achievements if a.title]
    out.section_metrics["achievements"] = build_section_metrics(
        "achievements", truth_ach, pred_ach
    )

    truth_proj = [p.get("name", "") for p in truth.projects if p.get("name")]
    pred_proj = [p.project_name for p in predicted.projects if p.project_name]
    out.section_metrics["projects"] = build_section_metrics(
        "projects", truth_proj, pred_proj
    )

    # Normalization: predicted canonical vs truth skill strings
    canonical_pred = [
        m.get("canonical_name", "")
        for m in (predicted.ontology_intelligence or {}).get("direct_matches", [])
        if m.get("canonical_name")
    ]
    if not canonical_pred:
        canonical_pred = pred_skills

    out.normalization_accuracy = normalization_accuracy(truth.skills, canonical_pred)

    # Ontology match rate: truth skills resolvable in MIND cache
    if is_ontology_ready():
        normalizer = OntologyNormalizer(get_ontology_cache())
        matched = 0
        for skill in truth.skills:
            rec, _ = normalizer.normalize_token(skill)
            if rec and rec.source == "direct":
                matched += 1
        out.ontology_match_accuracy = matched / len(truth.skills) if truth.skills else 1.0
    else:
        out.ontology_match_accuracy = 0.0

    return out


def aggregate_person_metrics(
    results: List[PersonComparisonResult],
) -> Dict[str, SectionMetrics]:
    """Mean F1 per section across evaluated profiles."""
    from app.evaluation.metrics import aggregate_section_metrics

    sections = [
        "skills",
        "education",
        "experience",
        "domains",
        "certifications",
        "achievements",
        "projects",
    ]
    aggregated: Dict[str, SectionMetrics] = {}
    for section in sections:
        rows = [
            r.section_metrics[section]
            for r in results
            if section in r.section_metrics
        ]
        if rows:
            agg = aggregate_section_metrics(rows)
            agg.section = section
            aggregated[section] = agg
    return aggregated
