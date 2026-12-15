from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import JSONBCompat

if TYPE_CHECKING:
    from app.models.screening import ScreeningResult


class Job(Base):
    """
    Recruiter job posting.  Extended with structured JD intelligence fields
    that align with JobRequirements used by the semantic matching engine.
    """

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)

    # Ontology-normalised skill lists
    required_skills: Mapped[list] = mapped_column(JSONBCompat, default=list)
    preferred_skills: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)
    optional_skills: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)

    # Structured JD intelligence (populated by JD parser or manually)
    domains: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)
    responsibilities: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)
    education_requirements: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)
    certification_requirements: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)
    min_experience_years: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    domain_profile: Mapped[Optional[str]] = mapped_column(String(64), default="software")

    # Raw JD + parser metadata
    jd_raw_text: Mapped[Optional[str]] = mapped_column(Text)
    jd_parsed: Mapped[Optional[dict]] = mapped_column(JSONBCompat, default=dict)

    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    screening_results: Mapped[List["ScreeningResult"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
