"""
Screening schemas — recruiter-grade matching result layer.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ScreeningRequest(BaseModel):
    resume_id: int
    job_id: int
    domain_profile: Optional[str] = None  # override job's domain_profile


class BulkScreeningRequest(BaseModel):
    """Screen multiple candidates against a single job posting."""

    job_id: int
    resume_ids: List[int] = Field(..., min_length=1, max_length=100)
    domain_profile: Optional[str] = None


class ScreeningResponse(BaseModel):
    """
    Full recruiter-grade screening result.

    skill_breakdown holds the rich MatchReport.score_breakdown dict plus
    extended fields for the audit panel.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    resume_id: int
    job_id: int
    match_score: float = Field(ge=0, le=100)
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    ai_summary: Optional[str] = None
    skill_breakdown: Dict[str, Any] = {}
    created_at: datetime

    # Convenience fields unpacked from skill_breakdown for UI consumers
    @property
    def score_breakdown(self) -> Dict[str, float]:
        return {
            k: v for k, v in (self.skill_breakdown or {}).items()
            if isinstance(v, (int, float))
        }

    @property
    def recommendations(self) -> List[str]:
        return self.skill_breakdown.get("recommendations", [])

    @property
    def inferred_strengths(self) -> List[str]:
        return self.skill_breakdown.get("inferred_strengths", [])

    @property
    def gap_analysis(self) -> List[Dict]:
        return self.skill_breakdown.get("gap_analysis", [])


class CandidateRankEntry(BaseModel):
    """Single candidate in a ranked list for a job."""

    rank: int
    resume_id: int
    candidate_name: Optional[str] = None
    email: Optional[str] = None
    match_score: float
    skill_coverage: float = 0.0       # % of required skills matched
    experience_score: float = 0.0
    domain_alignment: float = 0.0
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    inferred_strengths: List[str] = []
    recommendations: List[str] = []
    score_breakdown: Dict[str, float] = {}
    screening_id: Optional[int] = None
    screened_at: Optional[datetime] = None
    # Flag for shortlist recommendation (score >= threshold)
    shortlisted: bool = False
    ai_summary: Optional[str] = None


class JobRankingResponse(BaseModel):
    """Ranked candidate list for a job posting."""

    job_id: int
    job_title: str
    total_candidates: int
    shortlisted_count: int
    shortlist_threshold: float = 70.0
    candidates: List[CandidateRankEntry] = []


class BulkScreeningResponse(BaseModel):
    job_id: int
    screened: int
    failed: int
    results: List[ScreeningResponse] = []
    errors: List[str] = []
