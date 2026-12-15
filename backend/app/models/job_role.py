from datetime import date, datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import JSONBCompat

if TYPE_CHECKING:
    from app.models.company import Company


class JobRole(Base):
    """
    Normalized job posting from hiring sheets — analytics-ready.

    Distinct from `Job` (user-managed postings for resume screening).
    """

    __tablename__ = "job_roles"
    __table_args__ = (UniqueConstraint("dedupe_hash", name="uq_job_roles_dedupe_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)

    title: Mapped[str] = mapped_column(String(512), nullable=False)
    employment_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_sheet: Mapped[str] = mapped_column(String(128), nullable=False)

    location: Mapped[Optional[str]] = mapped_column(String(512))
    experience: Mapped[Optional[str]] = mapped_column(String(255))
    required_skills: Mapped[list] = mapped_column(JSONBCompat, default=list)
    job_link: Mapped[Optional[str]] = mapped_column(Text)
    posted_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[Optional[str]] = mapped_column(String(64))

    dedupe_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    raw_metadata: Mapped[Optional[dict]] = mapped_column(JSONBCompat, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    company: Mapped["Company"] = relationship(back_populates="job_roles")
