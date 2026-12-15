from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status

from app.config import get_settings
from app.evaluation.benchmark import ResumeBenchmarkRunner
from app.evaluation.reports import format_benchmark_summary, recruiter_quality_dashboard
from app.evaluation.types import SectionMetrics
from app.schemas.evaluation import BenchmarkRunRequest, BenchmarkRunResponse, SectionMetricsSchema

router = APIRouter()
settings = get_settings()


@router.post("/benchmark/run", response_model=BenchmarkRunResponse)
def run_benchmark(payload: BenchmarkRunRequest):
    """
    Run parser quality benchmark against structured CSV ground truth.

    Requires dataset at app/datasets/resumes/structured/ (people.csv, etc.).
    """
    base = Path(__file__).resolve().parents[1]
    dataset_path = Path(payload.dataset_path) if payload.dataset_path else (
        base / settings.structured_resume_dataset_path
    )

    if not dataset_path.is_dir():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Structured dataset not found: {dataset_path}",
        )

    report_path = None
    if payload.write_report:
        report_path = dataset_path / "reports" / "latest_benchmark.json"

    try:
        runner = ResumeBenchmarkRunner(dataset_path)
        report = runner.run(
            max_samples=payload.max_samples,
            write_report_path=report_path,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    sections = {
        k: SectionMetricsSchema(**v.to_dict())
        for k, v in report.aggregate_sections.items()
    }

    return BenchmarkRunResponse(
        dataset_path=str(dataset_path),
        samples_evaluated=report.samples_evaluated,
        samples_failed=report.samples_failed,
        engine_version=report.engine_version,
        mean_normalization_accuracy=report.mean_normalization_accuracy,
        mean_ontology_match_accuracy=report.mean_ontology_match_accuracy,
        aggregate_sections=sections,
        failure_analytics=report.failure_analytics,
        summary=format_benchmark_summary(report),
        dashboard=recruiter_quality_dashboard(report),
    )
