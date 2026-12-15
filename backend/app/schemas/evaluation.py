from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class BenchmarkRunRequest(BaseModel):
    max_samples: int = Field(default=100, ge=1, le=5000)
    dataset_path: Optional[str] = None
    write_report: bool = False


class SectionMetricsSchema(BaseModel):
    section: str
    precision: float
    recall: float
    f1: float
    support_truth: int
    support_pred: int
    coverage: float


class BenchmarkRunResponse(BaseModel):
    dataset_path: str
    samples_evaluated: int
    samples_failed: int
    engine_version: str
    mean_normalization_accuracy: float
    mean_ontology_match_accuracy: float
    aggregate_sections: Dict[str, SectionMetricsSchema] = {}
    failure_analytics: Dict[str, int] = {}
    summary: str = ""
    dashboard: Dict[str, Any] = {}
