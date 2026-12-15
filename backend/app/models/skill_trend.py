from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.database.types import JSONBCompat


class SkillTrend(Base):
    """
    Aggregated skill frequency for career analytics.

    Updated on each ETL run — supports trend analysis and recommendations.
    """

    __tablename__ = "skill_trends"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    skill_name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    frequency: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Analytics dimensions: {"intern": 120, "full_time_fresher": 80, ...}
    by_employment_type: Mapped[dict] = mapped_column(JSONBCompat, default=dict)
    by_sheet: Mapped[dict] = mapped_column(JSONBCompat, default=dict)
    top_companies: Mapped[Optional[list]] = mapped_column(JSONBCompat, default=list)

    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
