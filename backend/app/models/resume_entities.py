"""
Normalized resume intelligence entities — relational layer for analytics & ranking.

Hybrid architecture:
  - `resumes` holds denormalized profile fields + JSONB snapshots
  - Child tables enable indexed recruiter queries (skills, companies, domains)
  - Cascade delete keeps orphan-free Neon storage
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import JSONBCompat

if TYPE_CHECKING:
    from app.models.resume import Resume


class ResumeEducation(Base):
    __tablename__ = "resume_education"
    __table_args__ = (Index("ix_resume_education_resume_id", "resume_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
    )
    degree: Mapped[Optional[str]] = mapped_column(String(255))
    specialization: Mapped[Optional[str]] = mapped_column(String(255))
    institution: Mapped[Optional[str]] = mapped_column(String(512))
    cgpa: Mapped[Optional[str]] = mapped_column(String(32))
    start_year: Mapped[Optional[str]] = mapped_column(String(16))
    end_year: Mapped[Optional[str]] = mapped_column(String(16))

    resume: Mapped["Resume"] = relationship(back_populates="education_records")


class ResumeExperience(Base):
    __tablename__ = "resume_experience"
    __table_args__ = (
        Index("ix_resume_experience_resume_id", "resume_id"),
        Index("ix_resume_experience_company_name", "company_name"),
        Index(
            "ix_resume_experience_technologies_gin",
            "technologies",
            postgresql_using="gin",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
    )
    company_name: Mapped[Optional[str]] = mapped_column(String(512))
    role: Mapped[Optional[str]] = mapped_column(String(255))
    duration: Mapped[Optional[str]] = mapped_column(String(128))
    start_date: Mapped[Optional[str]] = mapped_column(String(64))
    end_date: Mapped[Optional[str]] = mapped_column(String(64))
    description: Mapped[Optional[str]] = mapped_column(Text)
    technologies: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)

    resume: Mapped["Resume"] = relationship(back_populates="experience_records")


class ResumeProject(Base):
    __tablename__ = "resume_projects"
    __table_args__ = (
        Index("ix_resume_projects_resume_id", "resume_id"),
        Index(
            "ix_resume_projects_technologies_gin",
            "technologies",
            postgresql_using="gin",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
    )
    project_name: Mapped[Optional[str]] = mapped_column(String(512))
    description: Mapped[Optional[str]] = mapped_column(Text)
    technologies: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)
    github_link: Mapped[Optional[str]] = mapped_column(String(512))
    live_link: Mapped[Optional[str]] = mapped_column(String(512))

    resume: Mapped["Resume"] = relationship(back_populates="project_records")


class ResumeCertification(Base):
    __tablename__ = "resume_certifications"
    __table_args__ = (Index("ix_resume_certifications_resume_id", "resume_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
    )
    certificate_name: Mapped[Optional[str]] = mapped_column(String(512))
    issuer: Mapped[Optional[str]] = mapped_column(String(255))
    issue_date: Mapped[Optional[str]] = mapped_column(String(64))
    skills: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)

    resume: Mapped["Resume"] = relationship(back_populates="certification_records")


class ResumeAchievement(Base):
    __tablename__ = "resume_achievements"
    __table_args__ = (Index("ix_resume_achievements_resume_id", "resume_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[Optional[str]] = mapped_column(String(512))
    description: Mapped[Optional[str]] = mapped_column(Text)
    achievement_type: Mapped[Optional[str]] = mapped_column(String(64))
    rank: Mapped[Optional[str]] = mapped_column(String(64))

    resume: Mapped["Resume"] = relationship(back_populates="achievement_records")


class ResumeSkill(Base):
    __tablename__ = "resume_skills"
    __table_args__ = (
        Index("ix_resume_skills_resume_id", "resume_id"),
        Index("ix_resume_skills_skill_name", "skill_name"),
        Index("ix_resume_skills_category", "skill_category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
    )
    skill_name: Mapped[str] = mapped_column(String(128), nullable=False)
    skill_category: Mapped[Optional[str]] = mapped_column(String(64))
    confidence: Mapped[Optional[float]] = mapped_column(Float)
    # MIND ontology fields (v3 intelligence)
    canonical_name: Mapped[Optional[str]] = mapped_column(String(256))
    inferred: Mapped[bool] = mapped_column(Boolean, default=False)
    ontology_confidence: Mapped[Optional[float]] = mapped_column(Float)
    match_source: Mapped[Optional[str]] = mapped_column(String(32))

    resume: Mapped["Resume"] = relationship(back_populates="skill_records")


class ResumeDomain(Base):
    __tablename__ = "resume_domains"
    __table_args__ = (
        Index("ix_resume_domains_resume_id", "resume_id"),
        Index("ix_resume_domains_domain_name", "domain_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
    )
    domain_name: Mapped[str] = mapped_column(String(128), nullable=False)
    confidence: Mapped[Optional[float]] = mapped_column(Float)

    resume: Mapped["Resume"] = relationship(back_populates="domain_records")
