"""
Reusable resume parser benchmarking framework.

Usage:
  runner = ResumeBenchmarkRunner(dataset_path)
  report = runner.run(max_samples=500)
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from app.ai_engine.resume_intelligence.engine import ResumeIntelligenceEngine
from app.evaluation.comparison import aggregate_person_metrics, compare_profile
from app.evaluation.dataset_loader import StructuredResumeDataset
from app.evaluation.failure_analytics import aggregate_failure_counts, analyze_failures
from app.evaluation.reports import format_benchmark_summary, write_benchmark_report
from app.evaluation.text_builder import build_resume_text
from app.evaluation.types import BenchmarkReport, PersonComparisonResult, SectionMetrics
from app.evaluation.validators import validate_ground_truth

logger = logging.getLogger(__name__)


class ResumeBenchmarkRunner:
    """
    End-to-end benchmark: structured CSV ground truth vs intelligence engine.

    Architecture:
      CSV profiles → synthetic resume text → engine.extract() → compare → report
    """

    def __init__(
        self,
        dataset_path: Path,
        engine: Optional[ResumeIntelligenceEngine] = None,
    ) -> None:
        self.dataset_path = Path(dataset_path)
        self.engine = engine or ResumeIntelligenceEngine()
        self.dataset = StructuredResumeDataset(self.dataset_path)

    def run(
        self,
        max_samples: Optional[int] = 100,
        write_report_path: Optional[Path] = None,
    ) -> BenchmarkReport:
        if not self.dataset.is_loaded:
            self.dataset.load(max_people=max_samples)

        report = BenchmarkReport(
            dataset_path=str(self.dataset_path),
            engine_version=self.engine.VERSION,
        )

        person_results: list[PersonComparisonResult] = []
        all_failure_buckets: list[dict] = []

        for profile in self.dataset.iter_profiles(limit=max_samples):
            ok, errs = validate_ground_truth(profile)
            if not ok:
                report.samples_failed += 1
                logger.debug("Skip %s: %s", profile.person_id, errs)
                continue

            try:
                text = build_resume_text(profile)
                predicted = self.engine.extract(text)
                comp = compare_profile(profile, predicted)
                failures = analyze_failures(profile, predicted, comp)
                all_failure_buckets.append(failures)
                person_results.append(comp)
                report.samples_evaluated += 1
            except Exception as exc:
                report.samples_failed += 1
                logger.warning("Benchmark failed for %s: %s", profile.person_id, exc)

        report.person_results = person_results
        report.aggregate_sections = aggregate_person_metrics(person_results)
        report.failure_analytics = aggregate_failure_counts(all_failure_buckets)
        report.domain_breakdown = _aggregate_domain_metrics(person_results, self.dataset)

        if person_results:
            report.mean_normalization_accuracy = sum(
                p.normalization_accuracy for p in person_results
            ) / len(person_results)
            report.mean_ontology_match_accuracy = sum(
                p.ontology_match_accuracy for p in person_results
            ) / len(person_results)

        summary = format_benchmark_summary(report)
        logger.info(summary)

        if write_report_path:
            write_benchmark_report(report, write_report_path)

        return report


def _aggregate_domain_metrics(
    person_results: list[PersonComparisonResult],
    dataset: StructuredResumeDataset,
) -> dict[str, dict[str, float]]:
    """
    Domain-wise benchmark analytics — precision/recall/F1 per primary domain label.
    """
    from collections import defaultdict

    buckets: dict[str, list[PersonComparisonResult]] = defaultdict(list)
    profile_domain: dict[str, str] = {}

    for profile in dataset.iter_profiles():
        dom = (profile.domains[0] if profile.domains else "general").lower()
        profile_domain[profile.person_id] = dom

    for comp in person_results:
        dom = profile_domain.get(comp.person_id, "general")
        buckets[dom].append(comp)

    out: dict[str, dict[str, float]] = {}
    for dom, rows in buckets.items():
        if not rows:
            continue
        skills_rows = [r.section_metrics.get("skills") for r in rows if "skills" in r.section_metrics]
        if not skills_rows:
            continue
        agg = SectionMetrics(section=dom)
        agg.precision = sum(s.precision for s in skills_rows) / len(skills_rows)
        agg.recall = sum(s.recall for s in skills_rows) / len(skills_rows)
        agg.f1 = sum(s.f1 for s in skills_rows) / len(skills_rows)
        agg.coverage = sum(s.coverage for s in skills_rows) / len(skills_rows)
        out[dom] = {
            "samples": float(len(rows)),
            "precision": round(agg.precision, 4),
            "recall": round(agg.recall, 4),
            "f1": round(agg.f1, 4),
            "coverage": round(agg.coverage, 4),
            "mean_normalization_accuracy": round(
                sum(r.normalization_accuracy for r in rows) / len(rows), 4
            ),
            "mean_ontology_match_accuracy": round(
                sum(r.ontology_match_accuracy for r in rows) / len(rows), 4
            ),
        }
    return out
