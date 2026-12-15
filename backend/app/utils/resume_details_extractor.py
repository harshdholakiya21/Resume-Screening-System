"""
Resume details extraction — public facade over Resume Intelligence Engine v2.

Legacy import path preserved:
  ResumeDetailsExtractor.extract(text) → ExtractedResumeDetails (compat wrapper)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional

from app.ai_engine.resume_intelligence import ResumeIntelligenceEngine
from app.ai_engine.resume_intelligence.models import ResumeIntelligenceResult


@dataclass
class EducationEntry:
    """Backward-compatible education entry."""
    degree: Optional[str] = None
    institution: Optional[str] = None
    year: Optional[str] = None
    raw: Optional[str] = None


@dataclass
class ExperienceEntry:
    """Backward-compatible experience entry."""
    title: Optional[str] = None
    company: Optional[str] = None
    duration: Optional[str] = None
    description: Optional[str] = None
    raw: Optional[str] = None


@dataclass
class ExtractedResumeDetails:
    """
    Compatibility wrapper around ResumeIntelligenceResult.

    New consumers should use ResumeIntelligenceResult.to_dict() directly.
    """

    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    location: Optional[str] = None
    headline: Optional[str] = None
    summary: Optional[str] = None
    skills: list[str] = field(default_factory=list)
    education: list[EducationEntry] = field(default_factory=list)
    experience: list[ExperienceEntry] = field(default_factory=list)
    intelligence: Optional[ResumeIntelligenceResult] = None

    def to_dict(self) -> dict[str, Any]:
        if self.intelligence:
            return self.intelligence.to_dict()
        return {
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone,
            "linkedin_url": self.linkedin_url,
            "github_url": self.github_url,
            "portfolio_url": self.portfolio_url,
            "location": self.location,
            "headline": self.headline,
            "summary": self.summary,
            "skills_flat": self.skills,
            "education": [e.__dict__ for e in self.education],
            "experience": [e.__dict__ for e in self.experience],
        }


class ResumeDetailsExtractor:
    """Facade — delegates to ResumeIntelligenceEngine."""

    def __init__(self) -> None:
        self._engine = ResumeIntelligenceEngine()

    def extract(self, text: str) -> ExtractedResumeDetails:
        result = self._engine.extract(text)
        return _wrap_result(result)


def _wrap_result(result: ResumeIntelligenceResult) -> ExtractedResumeDetails:
    p = result.personal_info
    edu_compat = [
        EducationEntry(
            degree=e.degree,
            institution=e.university or e.college,
            year=e.graduation_year,
            raw=e.raw,
        )
        for e in result.education
    ]
    exp_compat = [
        ExperienceEntry(
            title=e.role,
            company=e.company_name,
            duration=e.duration,
            description="\n".join(e.responsibilities) if e.responsibilities else None,
            raw=e.raw,
        )
        for e in result.experience
    ]
    return ExtractedResumeDetails(
        full_name=p.full_name,
        email=p.email,
        phone=p.phone,
        linkedin_url=p.linkedin,
        github_url=p.github,
        portfolio_url=p.portfolio,
        location=p.location,
        headline=p.headline,
        summary=result.summary,
        skills=result.skills.flat_list(),
        education=edu_compat,
        experience=exp_compat,
        intelligence=result,
    )
