"""
Data models for Resume Intelligence Engine output.

Designed for recruiter analytics, semantic matching, and ranking pipelines.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ScoredField:
    value: Optional[str] = None
    confidence: float = 0.0


@dataclass
class PersonalInfo:
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    location: Optional[str] = None
    headline: Optional[str] = None
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EducationRecord:
    degree: Optional[str] = None
    specialization: Optional[str] = None
    college: Optional[str] = None
    university: Optional[str] = None
    cgpa: Optional[str] = None
    graduation_year: Optional[str] = None
    raw: Optional[str] = None
    confidence: float = 0.0


@dataclass
class ExperienceRecord:
    company_name: Optional[str] = None
    role: Optional[str] = None
    duration: Optional[str] = None
    responsibilities: List[str] = field(default_factory=list)
    technologies: List[str] = field(default_factory=list)
    raw: Optional[str] = None
    confidence: float = 0.0


@dataclass
class ProjectRecord:
    project_name: Optional[str] = None
    duration: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = field(default_factory=list)
    github_link: Optional[str] = None
    live_link: Optional[str] = None
    raw: Optional[str] = None
    confidence: float = 0.0


@dataclass
class CertificationRecord:
    title: Optional[str] = None
    issuer: Optional[str] = None
    issue_date: Optional[str] = None
    related_skills: List[str] = field(default_factory=list)
    raw: Optional[str] = None
    confidence: float = 0.0


@dataclass
class AchievementRecord:
    title: Optional[str] = None
    category: Optional[str] = None  # hackathon | ranking | award | scholarship | coding
    description: Optional[str] = None
    raw: Optional[str] = None
    confidence: float = 0.0


@dataclass
class CodingProfile:
    platform: str
    url: str
    confidence: float = 0.0


@dataclass
class CategorizedSkills:
    programming_languages: List[str] = field(default_factory=list)
    frontend: List[str] = field(default_factory=list)
    backend: List[str] = field(default_factory=list)
    databases: List[str] = field(default_factory=list)
    cloud: List[str] = field(default_factory=list)
    devops: List[str] = field(default_factory=list)
    ai_ml: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    cybersecurity: List[str] = field(default_factory=list)
    methodologies: List[str] = field(default_factory=list)
    engineering: List[str] = field(default_factory=list)  # legacy mirror of tools subset
    soft_skills: List[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, List[str]]:
        return asdict(self)

    def flat_list(self) -> List[str]:
        seen: set[str] = set()
        out: List[str] = []
        for items in asdict(self).values():
            for s in items:
                if s not in seen:
                    seen.add(s)
                    out.append(s)
        return sorted(out, key=lambda x: (-len(x), x))


@dataclass
class ExtractionMeta:
    engine_version: str = "2.1"
    spacy_enabled: bool = False
    overall_confidence: float = 0.0
    skills_confidence: float = 0.0
    experience_confidence: float = 0.0
    education_confidence: float = 0.0
    projects_confidence: float = 0.0
    section_coverage: Dict[str, bool] = field(default_factory=dict)
    # MIND ontology intelligence (v3+)
    ontology_enabled: bool = False
    ontology_confidence: float = 0.0
    canonical_skill_count: int = 0
    inferred_skill_count: int = 0


@dataclass
class ResumeIntelligenceResult:
    """Full structured intelligence payload stored in metadata.extracted_details."""

    personal_info: PersonalInfo = field(default_factory=PersonalInfo)
    education: List[EducationRecord] = field(default_factory=list)
    experience: List[ExperienceRecord] = field(default_factory=list)
    projects: List[ProjectRecord] = field(default_factory=list)
    skills: CategorizedSkills = field(default_factory=CategorizedSkills)
    certifications: List[CertificationRecord] = field(default_factory=list)
    achievements: List[AchievementRecord] = field(default_factory=list)
    coding_profiles: List[CodingProfile] = field(default_factory=list)
    soft_skills: List[str] = field(default_factory=list)
    domains: List[str] = field(default_factory=list)
    summary: Optional[str] = None
    extraction_meta: ExtractionMeta = field(default_factory=ExtractionMeta)
    ontology_intelligence: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "personal_info": self.personal_info.to_dict(),
            "education": [asdict(e) for e in self.education],
            "experience": [asdict(e) for e in self.experience],
            "projects": [asdict(p) for p in self.projects],
            "skills": self.skills.to_dict(),
            "certifications": [asdict(c) for c in self.certifications],
            "achievements": [asdict(a) for a in self.achievements],
            "coding_profiles": [asdict(c) for c in self.coding_profiles],
            "soft_skills": self.soft_skills,
            "domains": self.domains,
            "summary": self.summary,
            "extraction_meta": asdict(self.extraction_meta),
            "ontology_intelligence": self.ontology_intelligence,
            # Backward compatibility — flat fields used by older clients
            "full_name": self.personal_info.full_name,
            "email": self.personal_info.email,
            "phone": self.personal_info.phone,
            "linkedin_url": self.personal_info.linkedin,
            "github_url": self.personal_info.github,
            "portfolio_url": self.personal_info.portfolio,
            "location": self.personal_info.location,
            "headline": self.personal_info.headline,
            "skills_flat": self.skills.flat_list(),
        }
