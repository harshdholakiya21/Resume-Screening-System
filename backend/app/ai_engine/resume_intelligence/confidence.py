"""
Confidence scoring for extracted entities (0.0–1.0).

Heuristics:
  - Regex exact match → high
  - Section-aware context → medium-high
  - Inferred / partial → medium-low
"""

from __future__ import annotations


def clamp(value: float) -> float:
    return max(0.0, min(1.0, round(value, 2)))


def score_regex_match(matched: bool, strong: bool = True) -> float:
    if not matched:
        return 0.0
    return clamp(0.95 if strong else 0.85)


def score_section_context(in_correct_section: bool, base: float = 0.75) -> float:
    return clamp(base + 0.15 if in_correct_section else 0.0)


def score_inference(evidence_count: int, max_evidence: int = 3) -> float:
    if evidence_count <= 0:
        return 0.0
    return clamp(0.45 + (0.4 * min(evidence_count, max_evidence) / max_evidence))


def combine_scores(*scores: float) -> float:
    valid = [s for s in scores if s > 0]
    if not valid:
        return 0.0
    return clamp(sum(valid) / len(valid))
