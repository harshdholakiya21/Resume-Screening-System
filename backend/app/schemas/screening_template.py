"""
Screening template schemas — dataset-powered role intelligence for recruiters.

A screening template is a row from the preloaded hiring dataset (job_roles + companies).
Activating a template creates a recruiter `Job` (screening requirement) used by semantic matching.
"""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.job import JobResponse


class ScreeningTemplateStats(BaseModel):
    """Platform dataset scale for recruiter dashboards."""

    companies: int
    job_roles: int
    active_job_roles: int
    employment_types: List[str] = []


class ScreeningTemplatePreview(BaseModel):
    """Read-only view of a dataset role before activating for screening."""

    job_role_id: int
    company_id: int
    company_name: str
    title: str
    employment_type: str
    employment_type_label: Optional[str] = None
    source_sheet: str
    location: Optional[str] = None
    experience: Optional[str] = None
    required_skills: List[str] = []
    normalized_skills: List[str] = []
    domain_profile: str = "software"
    domains: List[str] = []
    ontology_version: str = "mind_1.0"
    job_link: Optional[str] = None
    posted_date: Optional[date] = None


class ScreeningTemplateListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: List[ScreeningTemplatePreview]


class ActivateTemplateResponse(BaseModel):
    """Result of turning a dataset template into an active screening requirement."""

    job: JobResponse
    created: bool = Field(description="True if new screening role was created; False if reused")
    template: ScreeningTemplatePreview
