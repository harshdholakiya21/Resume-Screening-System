"""
Evaluation metrics — precision, recall, F1, coverage, normalization accuracy.

Uses set-based overlap on normalized canonical tokens unless noted.
"""

from __future__ import annotations

from typing import Iterable, List, Set, Tuple

from app.evaluation.types import SectionMetrics


def normalize_token_set(items: Iterable[str]) -> Set[str]:
    """Lowercase normalized set for overlap metrics."""
    out: Set[str] = set()
    for item in items:
        if not item:
            continue
        t = str(item).strip().lower()
        if t:
            out.add(t)
    return out


def canonical_token_set(items: Iterable[str]) -> Set[str]:
    """Preserve display form but compare case-insensitively via lowered key."""
    return normalize_token_set(items)


def precision_recall_f1(
    truth: Set[str],
    predicted: Set[str],
) -> Tuple[float, float, float]:
    if not predicted and not truth:
        return 1.0, 1.0, 1.0
    if not predicted:
        return 0.0, 0.0, 0.0
    if not truth:
        return 0.0, 1.0, 0.0

    tp = len(truth & predicted)
    precision = tp / len(predicted) if predicted else 0.0
    recall = tp / len(truth) if truth else 0.0
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return precision, recall, f1


def extraction_coverage(truth: Set[str], predicted: Set[str]) -> float:
    """
    Fraction of ground-truth items with at least one predicted match.
    Alias for recall on set extraction tasks.
    """
    if not truth:
        return 1.0 if not predicted else 0.0
    return len(truth & predicted) / len(truth)


def build_section_metrics(
    section: str,
    truth_items: Iterable[str],
    pred_items: Iterable[str],
) -> SectionMetrics:
    truth = normalize_token_set(truth_items)
    pred = normalize_token_set(pred_items)
    p, r, f1 = precision_recall_f1(truth, pred)
    return SectionMetrics(
        section=section,
        precision=p,
        recall=r,
        f1=f1,
        support_truth=len(truth),
        support_pred=len(pred),
        coverage=extraction_coverage(truth, pred),
    )


def normalization_accuracy(
    truth_skills: Iterable[str],
    predicted_canonical: Iterable[str],
    predicted_aliases: Iterable[str] | None = None,
) -> float:
    """
    Fraction of predicted skills that align with a truth skill (fuzzy overlap).
    Used to measure ontology normalization quality vs dataset labels.
    """
    truth = normalize_token_set(truth_skills)
    pred = normalize_token_set(predicted_canonical)
    if predicted_aliases:
        pred |= normalize_token_set(predicted_aliases)
    if not pred:
        return 1.0 if not truth else 0.0
    if not truth:
        return 0.0
    matched = sum(
        1
        for p in pred
        if p in truth or any(p in t or t in p for t in truth)
    )
    return matched / len(pred)


def aggregate_section_metrics(
    rows: List[SectionMetrics],
) -> SectionMetrics:
    """Micro-average precision/recall across samples."""
    if not rows:
        return SectionMetrics(section="aggregate")

    total_tp_pred = sum(
        round(m.precision * m.support_pred) for m in rows if m.support_pred
    )
    total_pred = sum(m.support_pred for m in rows)
    total_tp_truth = sum(round(m.recall * m.support_truth) for m in rows if m.support_truth)
    total_truth = sum(m.support_truth for m in rows)

    precision = total_tp_pred / total_pred if total_pred else 0.0
    recall = total_tp_truth / total_truth if total_truth else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )
    return SectionMetrics(
        section="aggregate",
        precision=precision,
        recall=recall,
        f1=f1,
        support_truth=total_truth,
        support_pred=total_pred,
        coverage=recall,
    )
