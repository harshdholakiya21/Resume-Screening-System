from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import JSONBCompat

if TYPE_CHECKING:
    from app.models.job import Job
    from app.models.resume import Resume


class ScreeningResult(Base):
    __tablename__ = "screening_results"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"))
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    match_score: Mapped[float] = mapped_column(Float, nullable=False)
    matched_skills: Mapped[list] = mapped_column(JSONBCompat, default=list)
    missing_skills: Mapped[list] = mapped_column(JSONBCompat, default=list)
    ai_summary: Mapped[Optional[str]] = mapped_column(Text)
    skill_breakdown: Mapped[Optional[dict]] = mapped_column(JSONBCompat, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    resume: Mapped["Resume"] = relationship(back_populates="screening_results")
    job: Mapped["Job"] = relationship(back_populates="screening_results")
