"""Portable SQLAlchemy column types supporting both PostgreSQL (JSONB) and SQLite (JSON)."""

from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB

JSONBCompat = JSON().with_variant(JSONB(), "postgresql")
