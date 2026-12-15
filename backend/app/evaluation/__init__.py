"""
Resume parser evaluation & benchmarking.

Public API:
  ResumeBenchmarkRunner — compare engine output vs structured CSV ground truth
"""

from app.evaluation.benchmark import ResumeBenchmarkRunner
from app.evaluation.dataset_loader import StructuredResumeDataset
from app.evaluation.types import BenchmarkReport, GroundTruthProfile

__all__ = [
    "ResumeBenchmarkRunner",
    "StructuredResumeDataset",
    "BenchmarkReport",
    "GroundTruthProfile",
]
