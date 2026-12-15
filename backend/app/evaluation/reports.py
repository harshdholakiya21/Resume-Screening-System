"""
Recruiter-grade parser quality reports — JSON and human-readable summaries.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from app.evaluation.types import BenchmarkReport


def format_benchmark_summary(report: BenchmarkReport) -> str:
    lines = [
        f"Benchmark: {report.samples_evaluated} evaluated, {report.samples_failed} failed",
        f"Engine: {report.engine_version}",
        f"Normalization accuracy: {report.mean_normalization_accuracy:.2%}",
        f"Ontology match accuracy: {report.mean_ontology_match_accuracy:.2%}",
    ]
    for section, metrics in report.aggregate_sections.items():
        lines.append(
            f"  {section}: P={metrics.precision:.2%} R={metrics.recall:.2%} "
            f"F1={metrics.f1:.2%} coverage={metrics.coverage:.2%}"
        )
    if report.domain_breakdown:
        lines.append("Domain breakdown (skills F1):")
        for dom, stats in sorted(report.domain_breakdown.items()):
            lines.append(
                f"  {dom}: n={int(stats.get('samples', 0))} "
                f"F1={stats.get('f1', 0):.2%} norm={stats.get('mean_normalization_accuracy', 0):.2%}"
            )
    if report.failure_analytics:
        lines.append(f"Failures: {report.failure_analytics}")
    return "\n".join(lines)


def write_benchmark_report(report: BenchmarkReport, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(report.to_dict(), fh, indent=2)


def recruiter_quality_dashboard(report: BenchmarkReport) -> Dict[str, Any]:
    """
    Analytics-ready structure for dashboards / future BI export.
    """
    return {
        "summary": {
            "samples": report.samples_evaluated,
            "engine_version": report.engine_version,
            "normalization_accuracy": report.mean_normalization_accuracy,
            "ontology_match_accuracy": report.mean_ontology_match_accuracy,
        },
        "sections": {
            k: v.to_dict() for k, v in report.aggregate_sections.items()
        },
        "failure_analytics": report.failure_analytics,
        "domain_breakdown": report.domain_breakdown,
        "skill_frequencies": _top_failure_keys(report, "missed_skills"),
    }


def _top_failure_keys(report: BenchmarkReport, key: str, limit: int = 20) -> Dict[str, int]:
    from collections import Counter

    c: Counter[str] = Counter()
    for person in report.person_results:
        for item in person.failures.get(key, []):
            c[item] += 1
    return dict(c.most_common(limit))
