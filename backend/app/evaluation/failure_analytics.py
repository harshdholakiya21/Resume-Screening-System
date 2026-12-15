"""
Extraction failure analytics — missed skills, noise, duplicates, ontology gaps.
"""

from __future__ import annotations

from collections import Counter
from typing import Dict, List, Set

from app.ai_engine.resume_intelligence.models import ResumeIntelligenceResult
from app.evaluation.metrics import normalize_token_set
from app.evaluation.types import GroundTruthProfile, PersonComparisonResult


def analyze_failures(
    truth: GroundTruthProfile,
    predicted: ResumeIntelligenceResult,
    comparison: PersonComparisonResult,
) -> Dict[str, List[str]]:
    """
    Per-person failure buckets for recruiter-grade quality reports.
    """
    truth_skills = normalize_token_set(truth.skills)
    pred_skills = normalize_token_set(predicted.skills.flat_list())

    missed = sorted(truth_skills - pred_skills)
    noisy = sorted(pred_skills - truth_skills)

    failures: Dict[str, List[str]] = {
        "missed_skills": missed[:30],
        "noisy_extraction": noisy[:30],
        "duplicate_entities": _find_duplicates(predicted),
        "invalid_normalization": _invalid_normalizations(predicted),
        "ontology_mismatches": _ontology_mismatches(truth, predicted),
    }
    comparison.failures = failures
    return failures


def _find_duplicates(predicted: ResumeIntelligenceResult) -> List[str]:
    flat = predicted.skills.flat_list()
    seen: Set[str] = set()
    dups: List[str] = []
    for s in flat:
        key = s.lower()
        if key in seen:
            dups.append(s)
        seen.add(key)
    return dups[:20]


def _invalid_normalizations(predicted: ResumeIntelligenceResult) -> List[str]:
    rejected = (predicted.ontology_intelligence or {}).get("rejected_tokens", [])
    return list(rejected)[:20]


def _ontology_mismatches(
    truth: GroundTruthProfile,
    predicted: ResumeIntelligenceResult,
) -> List[str]:
    """Truth skills with no direct ontology match (dataset label drift)."""
    from app.ontology.service import is_ontology_ready
    from app.ontology.normalizer import OntologyNormalizer
    from app.ontology.service import get_ontology_cache

    if not is_ontology_ready():
        return []

    normalizer = OntologyNormalizer(get_ontology_cache())
    mismatches: List[str] = []
    for skill in truth.skills[:40]:
        rec, reason = normalizer.normalize_token(skill)
        if reason or (rec and rec.source == "vocabulary"):
            mismatches.append(skill)
    return mismatches[:20]


def aggregate_failure_counts(
    all_failures: List[Dict[str, List[str]]],
) -> Dict[str, int]:
    """Aggregate failure tags across benchmark run."""
    counters: Counter[str] = Counter()
    for bucket in all_failures:
        for key, items in bucket.items():
            counters[key] += len(items)
    return dict(counters)
