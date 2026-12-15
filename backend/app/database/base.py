"""
SQLAlchemy declarative base for all ORM models.

Import models in alembic/env.py so Alembic autogenerate sees metadata.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared metadata registry for Resume, Job, ScreeningResult, Skill, etc."""

    pass
