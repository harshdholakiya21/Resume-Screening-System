"""
MIND ontology master skills — canonical reference table for analytics & matching.

Separate from legacy `skills` table (job-market trends). Enables:
  - Cross-resume canonical skill counts
  - Future pgvector / semantic embeddings on canonical_name
  - Company-specific scoring overlays
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.database.types import JSONBCompat


class MasterSkill(Base):
    __tablename__ = "master_skills"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    canonical_name: Mapped[str] = mapped_column(String(256), unique=True, nullable=False, index=True)
    aliases: Mapped[Optional[List[str]]] = mapped_column(JSONBCompat, default=list)
    skill_types: Mapped[Optional[List[str]]] = mapped_column(JSONBCompat, default=list)
    technical_domains: Mapped[Optional[List[str]]] = mapped_column(JSONBCompat, default=list)
    implied_skills: Mapped[Optional[List[str]]] = mapped_column(JSONBCompat, default=list)
    conceptual_aspects: Mapped[Optional[List[str]]] = mapped_column(JSONBCompat, default=list)
    source: Mapped[str] = mapped_column(String(64), default="mind_ontology")
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONBCompat, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
