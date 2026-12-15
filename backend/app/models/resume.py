"""
Resume — hybrid root entity for recruiter-grade intelligence storage.

Design:
  - Denormalized columns: fast profile lookup, ranking, API backward compatibility
  - extracted_details JSONB: full intelligence snapshot for LLM / debugging
  - Normalized child tables: indexed analytics (skills, companies, domains)
  - resume_text: canonical cleaned text for embeddings / semantic search (future)
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import JSONBCompat

if TYPE_CHECKING:
    from app.models.resume_entities import (
        ResumeAchievement,
        ResumeCertification,
        ResumeDomain,
        ResumeEducation,
        ResumeExperience,
        ResumeProject,
        ResumeSkill,
    )
    from app.models.screening import ScreeningResult


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    # --- Candidate profile (denormalized for screening & dashboards) ---
    candidate_name: Mapped[Optional[str]] = mapped_column(String(255), index=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(32))
    location: Mapped[Optional[str]] = mapped_column(String(255))
    linkedin_url: Mapped[Optional[str]] = mapped_column(String(512))
    github_url: Mapped[Optional[str]] = mapped_column(String(512))
    portfolio_url: Mapped[Optional[str]] = mapped_column(String(512))
    summary: Mapped[Optional[str]] = mapped_column(Text)

    # --- Full text & intelligence ---
    resume_text: Mapped[Optional[str]] = mapped_column(Text)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float)
    domains: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)
    extracted_details: Mapped[Optional[dict]] = mapped_column(JSONBCompat, default=dict)

    # --- Legacy / compatibility ---
    raw_text: Mapped[Optional[str]] = mapped_column(Text)  # mirrors resume_text on write
    extracted_skills: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSONBCompat, default=dict)

    # --- File upload metadata ---
    original_filename: Mapped[str] = mapped_column(String(512))
    file_type: Mapped[str] = mapped_column(String(16))
    file_path: Mapped[str] = mapped_column(String(512))
    page_count: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), default="uploaded")

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # --- Normalized intelligence (indexed for recruiter analytics) ---
    education_records: Mapped[List["ResumeEducation"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    experience_records: Mapped[List["ResumeExperience"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    project_records: Mapped[List["ResumeProject"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    certification_records: Mapped[List["ResumeCertification"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    achievement_records: Mapped[List["ResumeAchievement"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    skill_records: Mapped[List["ResumeSkill"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    domain_records: Mapped[List["ResumeDomain"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    screening_results: Mapped[List["ScreeningResult"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
    )
