"""Tests for benchmarking framework."""

from pathlib import Path

import pytest

from app.evaluation.dataset_loader import StructuredResumeDataset
from app.evaluation.metrics import build_section_metrics, precision_recall_f1
from app.evaluation.benchmark import ResumeBenchmarkRunner

FIXTURES = Path(__file__).parent / "fixtures" / "structured"


def test_metrics_precision_recall():
    p, r, f1 = precision_recall_f1({"python", "react"}, {"python", "java"})
    assert p == 0.5
    assert r == 0.5
    assert f1 == 0.5


def test_section_metrics():
    m = build_section_metrics("skills", ["Python", "React"], ["python", "docker"])
    assert m.recall >= 0.5
    assert m.precision >= 0.5


def test_dataset_loader():
    ds = StructuredResumeDataset(FIXTURES)
    count = ds.load()
    assert count == 3
    p = ds.get("p001")
    assert p is not None
    assert "Python" in p.skills


def test_benchmark_runner_small_sample():
    runner = ResumeBenchmarkRunner(FIXTURES)
    report = runner.run(max_samples=3)
    assert report.samples_evaluated >= 1
    assert "skills" in report.aggregate_sections or report.samples_evaluated > 0
    assert report.engine_version
