from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# --- Intelligence JSONB (API / debugging / LLM) ---


class PersonalInfoSchema(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    location: Optional[str] = None
    headline: Optional[str] = None
    confidence: float = 0.0


class EducationRecordSchema(BaseModel):
    degree: Optional[str] = None
    specialization: Optional[str] = None
    college: Optional[str] = None
    university: Optional[str] = None
    cgpa: Optional[str] = None
    graduation_year: Optional[str] = None
    raw: Optional[str] = None
    confidence: float = 0.0


class ExperienceRecordSchema(BaseModel):
    company_name: Optional[str] = None
    role: Optional[str] = None
    duration: Optional[str] = None
    responsibilities: List[str] = []
    technologies: List[str] = []
    raw: Optional[str] = None
    confidence: float = 0.0


class ProjectRecordSchema(BaseModel):
    project_name: Optional[str] = None
    duration: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = []
    github_link: Optional[str] = None
    live_link: Optional[str] = None
    raw: Optional[str] = None
    confidence: float = 0.0


class CertificationRecordSchema(BaseModel):
    title: Optional[str] = None
    issuer: Optional[str] = None
    issue_date: Optional[str] = None
    related_skills: List[str] = []
    raw: Optional[str] = None
    confidence: float = 0.0


class AchievementRecordSchema(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    raw: Optional[str] = None
    confidence: float = 0.0


class CodingProfileSchema(BaseModel):
    platform: str
    url: str
    confidence: float = 0.0


class CategorizedSkillsSchema(BaseModel):
    programming_languages: List[str] = []
    frontend: List[str] = []
    backend: List[str] = []
    databases: List[str] = []
    cloud: List[str] = []
    devops: List[str] = []
    ai_ml: List[str] = []
    tools: List[str] = []
    cybersecurity: List[str] = []
    methodologies: List[str] = []
    engineering: List[str] = []
    soft_skills: List[str] = []


class ExtractionMetaSchema(BaseModel):
    engine_version: str = "3.0"
    spacy_enabled: bool = False
    overall_confidence: float = 0.0
    skills_confidence: float = 0.0
    experience_confidence: float = 0.0
    education_confidence: float = 0.0
    projects_confidence: float = 0.0
    section_coverage: Dict[str, bool] = Field(default_factory=dict)
    ontology_enabled: bool = False
    ontology_confidence: float = 0.0
    canonical_skill_count: int = 0
    inferred_skill_count: int = 0


class OntologyMatchSchema(BaseModel):
    """Single ontology resolution (direct or inferred)."""

    canonical_name: str
    matched_alias: str = ""
    confidence: float = 0.0
    source: str = "direct"
    skill_types: List[str] = Field(default_factory=list)
    technical_domains: List[str] = Field(default_factory=list)
    implied_from: Optional[str] = None
    category: Optional[str] = None


class ReconstructionQualitySchema(BaseModel):
    """Quality metrics from the post-extraction reconstruction pass."""

    email_valid: bool = False
    email_repaired: bool = False
    urls_reconstructed: List[str] = Field(default_factory=list)
    cid_artifacts_removed: int = 0
    separator_lines_removed: int = 0
    label_lines_expanded: int = 0
    reconstruction_confidence: float = 0.0


class PreprocessingAuditSchema(BaseModel):
    """Document preprocessing audit for recruiter trust."""

    chars_before: int = 0
    chars_after: int = 0
    domain_primary: str = "general"
    domain_confidence: float = 0.0
    domain_scores: Dict[str, float] = Field(default_factory=dict)
    repaired_email: Optional[str] = None
    normalization_changes: List[str] = Field(default_factory=list)
    rejected_tokens: List[str] = Field(default_factory=list)
    quality: Optional[ReconstructionQualitySchema] = None


class DocumentSegmentSchema(BaseModel):
    key: str
    confidence: float = 0.0
    start_line: int = 0
    end_line: int = 0
    boundary_reason: str = ""
    char_count: int = 0


class OwnershipDecisionSchema(BaseModel):
    skill: str
    kept_category: str
    removed_from: List[str] = Field(default_factory=list)
    reason: str = ""


class DocumentStructureAuditSchema(BaseModel):
    """Structure-aware segmentation audit for recruiter panels."""

    domain_primary: str = "general"
    segments: List[DocumentSegmentSchema] = Field(default_factory=list)
    section_confidence: Dict[str, float] = Field(default_factory=dict)
    rejected_section_candidates: List[str] = Field(default_factory=list)
    ownership_decisions: List[OwnershipDecisionSchema] = Field(default_factory=list)
    layout_hints: Dict[str, Any] = Field(default_factory=dict)
    contact: Dict[str, Any] = Field(default_factory=dict)
    header_lines: int = 0


class OntologyIntelligenceSchema(BaseModel):
    """Full ontology audit exposed on GET /resumes/{id}."""

    ontology_version: str = "mind_1.0"
    canonical_skill_count: int = 0
    inferred_skill_count: int = 0
    direct_matches: List[OntologyMatchSchema] = Field(default_factory=list)
    inferred_matches: List[OntologyMatchSchema] = Field(default_factory=list)
    rejected_tokens: List[str] = Field(default_factory=list)
    normalization_log: List[str] = Field(default_factory=list)
    # Domain-aware suppressed inferences (e.g. frontend ecosystem on aerospace resume)
    suppressed_inferences: List[str] = Field(default_factory=list)
    preprocessing: Optional[PreprocessingAuditSchema] = None
    document_structure: Optional[DocumentStructureAuditSchema] = None


class ExtractedResumeDetailsSchema(BaseModel):
    personal_info: PersonalInfoSchema = Field(default_factory=PersonalInfoSchema)
    education: List[EducationRecordSchema] = []
    experience: List[ExperienceRecordSchema] = []
    projects: List[ProjectRecordSchema] = []
    skills: CategorizedSkillsSchema = Field(default_factory=CategorizedSkillsSchema)

    @model_validator(mode="before")
    @classmethod
    def _coerce_legacy_skills(cls, data: Any) -> Any:
        """Older rows stored skills as a flat list instead of categorized buckets."""
        if not isinstance(data, dict):
            return data
        skills = data.get("skills")
        if isinstance(skills, list):
            cleaned = [str(s).strip() for s in skills if s and str(s).strip()]
            data = {**data, "skills": {"tools": cleaned}}
        elif skills is None and isinstance(data.get("skills_flat"), list):
            cleaned = [
                str(s).strip() for s in data["skills_flat"] if s and str(s).strip()
            ]
            data = {**data, "skills": {"tools": cleaned}}
        return data
    certifications: List[CertificationRecordSchema] = []
    achievements: List[AchievementRecordSchema] = []
    coding_profiles: List[CodingProfileSchema] = []
    soft_skills: List[str] = []
    domains: List[str] = []
    summary: Optional[str] = None
    extraction_meta: ExtractionMetaSchema = Field(default_factory=ExtractionMetaSchema)
    ontology_intelligence: Optional[OntologyIntelligenceSchema] = None
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    location: Optional[str] = None
    headline: Optional[str] = None
    skills_flat: List[str] = []


# --- Normalized relational tables (DB entities) ---


class ResumeEducationDBSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    degree: Optional[str] = None
    specialization: Optional[str] = None
    institution: Optional[str] = None
    cgpa: Optional[str] = None
    start_year: Optional[str] = None
    end_year: Optional[str] = None


class ResumeExperienceDBSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    company_name: Optional[str] = None
    role: Optional[str] = None
    duration: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = []

    @field_validator("technologies", mode="before")
    @classmethod
    def default_technologies(cls, v: object) -> list:
        return v if isinstance(v, list) else []


class ResumeProjectDBSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_name: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = []

    @field_validator("technologies", mode="before")
    @classmethod
    def default_technologies(cls, v: object) -> list:
        return v if isinstance(v, list) else []


class ResumeCertificationDBSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    certificate_name: Optional[str] = None
    issuer: Optional[str] = None
    issue_date: Optional[str] = None
    skills: List[str] = []

    @field_validator("skills", mode="before")
    @classmethod
    def default_skills(cls, v: object) -> list:
        return v if isinstance(v, list) else []
    github_link: Optional[str] = None
    live_link: Optional[str] = None


class ResumeAchievementDBSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: Optional[str] = None
    description: Optional[str] = None
    achievement_type: Optional[str] = None
    rank: Optional[str] = None


class ResumeSkillDBSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    skill_name: str
    skill_category: Optional[str] = None
    confidence: Optional[float] = None
    canonical_name: Optional[str] = None
    inferred: bool = False
    ontology_confidence: Optional[float] = None
    match_source: Optional[str] = None


class ResumeDomainDBSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    domain_name: str
    confidence: Optional[float] = None


class ResumeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    summary: Optional[str] = None
    confidence_score: Optional[float] = None
    domains: List[str] = []
    original_filename: str
    file_type: str
    file_path: str
    page_count: Optional[int] = None
    status: str
    extracted_skills: List[str] = []
    extracted_details: Optional[ExtractedResumeDetailsSchema] = None
    metadata_: Optional[Dict[str, Any]] = None
    uploaded_at: datetime
    created_at: datetime
    education: List[ResumeEducationDBSchema] = []
    experience: List[ResumeExperienceDBSchema] = []
    projects: List[ResumeProjectDBSchema] = []
    certifications: List[ResumeCertificationDBSchema] = []
    achievements: List[ResumeAchievementDBSchema] = []
    skills: List[ResumeSkillDBSchema] = []
    domain_records: List[ResumeDomainDBSchema] = []


class ResumeUploadResponse(BaseModel):
    resume_id: int
    filename: str
    text_preview: str
    pages: int
    status: str = "uploaded"
    extracted_details: ExtractedResumeDetailsSchema
    # AI auto-screen against dataset job roles (company + role from DB)
    auto_screen_matches: List[Dict[str, Any]] = Field(default_factory=list)
    auto_screen_ms: Optional[int] = None
    domain_routing_audit: Optional[Dict[str, Any]] = None
