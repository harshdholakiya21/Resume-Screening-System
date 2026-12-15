"""Auto-screening schemas — AI matches against dataset job roles after resume upload."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class AutoScreenMatchSchema(BaseModel):
    """One semantic match: candidate vs a company role from the hiring dataset."""

    rank: int
    job_role_id: int
    job_id: int
    company_name: str
    role_title: str
    employment_type: Optional[str] = None
    employment_type_label: Optional[str] = None
    location: Optional[str] = None
    match_score: float = Field(ge=0, le=100)
    skill_coverage: float = Field(ge=0, le=100, default=0)
    direct_matches: int = 0
    inferred_matches: int = 0
    required_skills: List[str] = []
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    domain_alignment: float = 0
    role_fit_score: float = 0
    project_alignment_score: float = 0
    score_components: Dict[str, float] = Field(default_factory=dict)
    match_tier: str = "moderate"
    shortlisted: bool = False
    domain_routing: Optional[dict] = None
    job_primary_domain: Optional[str] = None
    job_role_family: Optional[str] = None


class DomainRoutingAuditSchema(BaseModel):
    candidate_context: dict = Field(default_factory=dict)
    roles_considered: int = 0
    roles_gated_out: int = 0
    compatible_role_families: List[str] = []
    rejected_role_families: List[str] = []
    gated_samples: List[dict] = Field(default_factory=list)


class AutoScreenResponse(BaseModel):
    resume_id: int
    screened_roles: int
    matches: List[AutoScreenMatchSchema] = []
    domain_routing_audit: Optional[DomainRoutingAuditSchema] = None
    processing_ms: Optional[int] = None


class ScreeningRoleOptionSchema(BaseModel):
    """Selectable screening target (activated job or activatable template)."""

    job_id: int
    job_role_id: Optional[int] = None
    label: str
    company_name: Optional[str] = None
    role_title: str
    required_skills_count: int = 0
    from_dataset: bool = False
