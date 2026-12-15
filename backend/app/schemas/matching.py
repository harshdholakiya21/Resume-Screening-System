from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SemanticMatchRequest(BaseModel):
    resume_id: int
    job_id: int
    domain_profile: str = Field(
        default="software",
        description="software | mechanical | aerospace | electrical | finance | healthcare",
    )


class SemanticMatchResponse(BaseModel):
    overall_score: float = Field(ge=0, le=100)
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    preferred_matched: List[str] = []
    inferred_strengths: List[str] = []
    domain_alignment: List[str] = []
    recommendations: List[str] = []
    score_breakdown: Dict[str, float] = {}
    gap_analysis: Dict[str, Any] = {}
    passes_threshold: bool = False


class GapAnalysisRequest(BaseModel):
    resume_id: int
    job_id: int
    domain_profile: str = "software"
