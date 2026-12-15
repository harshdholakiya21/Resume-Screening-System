"""
Database initialization and connectivity checks for Neon PostgreSQL.
"""

import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.database.base import Base
from app.database.session import engine

logger = logging.getLogger(__name__)
settings = get_settings()


def check_database_connection() -> bool:
    """
    Verify database connectivity at startup (SELECT 1).

    Returns True if the pool can reach the database; False on any SQLAlchemy/connection error.
    """
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        logger.info("Database connection verified (%s)", "sqlite" if settings.is_sqlite else "postgresql")
        return True
    except SQLAlchemyError:
        logger.exception("Failed to connect to database")
        return False


def create_tables() -> None:
    """
    Create ORM tables from metadata (development only).

    Production should use: alembic upgrade head
    """
    # Import all models so they register on Base.metadata before create_all
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    logger.info("Database tables ensured from ORM metadata")


def init_database() -> None:
    """
    Run startup database setup: connectivity test, optional table creation.
    Raises RuntimeError if Neon is unreachable.
    """
    if not check_database_connection():
        hint = (
            "Check DATABASE_URL."
            if settings.is_sqlite
            else "Check DATABASE_URL, sslmode=require, and use the *-pooler* host."
        )
        raise RuntimeError(f"Cannot connect to database. {hint}")

    if settings.db_auto_create_tables:
        create_tables()
