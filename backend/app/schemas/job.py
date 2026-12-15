"""
Job posting schemas — recruiter-grade JD intelligence layer.

JobCreate / JobUpdate carry full structured requirements so the semantic
matching engine can run without relying on opaque metadata_ blobs.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class JobParseRequest(BaseModel):
    """Ask the JD parser to extract structured requirements from raw text."""

    jd_text: str = Field(..., min_length=30, description="Raw job description text")


class JobIntelligenceSchema(BaseModel):
    """Parsed JD intelligence returned by the AI parser."""

    required_skills: List[str] = []
    preferred_skills: List[str] = []
    optional_skills: List[str] = []
    domains: List[str] = []
    responsibilities: List[str] = []
    education_requirements: List[str] = []
    certification_requirements: List[str] = []
    min_experience_years: Optional[float] = None
    domain_profile: str = "software"
    ontology_version: str = "mind_1.0"


class JobCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    # Skill lists — can be populated by AI parser or entered manually
    required_skills: List[str] = []
    preferred_skills: List[str] = []
    optional_skills: List[str] = []
    # Structured requirements
    domains: List[str] = []
    responsibilities: List[str] = []
    education_requirements: List[str] = []
    certification_requirements: List[str] = []
    min_experience_years: Optional[float] = None
    domain_profile: str = "software"
    # Raw JD text (stored for audit / re-parsing)
    jd_raw_text: Optional[str] = None


class JobUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    required_skills: Optional[List[str]] = None
    preferred_skills: Optional[List[str]] = None
    optional_skills: Optional[List[str]] = None
    domains: Optional[List[str]] = None
    responsibilities: Optional[List[str]] = None
    education_requirements: Optional[List[str]] = None
    certification_requirements: Optional[List[str]] = None
    min_experience_years: Optional[float] = None
    domain_profile: Optional[str] = None
    is_active: Optional[bool] = None


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: Optional[str] = None
    required_skills: List[str] = []
    preferred_skills: List[str] = []
    optional_skills: List[str] = []
    domains: List[str] = []
    responsibilities: List[str] = []
    education_requirements: List[str] = []
    certification_requirements: List[str] = []
    min_experience_years: Optional[float] = None
    domain_profile: str = "software"
    jd_parsed: Optional[Dict[str, Any]] = None
    is_active: bool
    created_at: datetime
    # Denormalized stats (populated by ranking endpoint)
    candidate_count: Optional[int] = None
    top_score: Optional[float] = None
