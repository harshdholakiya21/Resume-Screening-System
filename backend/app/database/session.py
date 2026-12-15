"""
SQLAlchemy engine and session factory for Neon PostgreSQL (serverless).

Neon-specific notes:
- Use the *-pooler* hostname (e.g. ep-xxx-pooler.region.aws.neon.tech) so PgBouncer
  multiplexes connections — critical for serverless / short-lived app workers.
- sslmode=require is mandatory; enforced via URL and connect_args below.
- pool_pre_ping avoids errors when Neon reclaims idle connections.
- pool_recycle should stay below Neon's idle connection timeout (often ~5 min).
- Keep pool_size modest; the pooler handles concurrency, not large app-side pools.
"""

import logging
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def _build_connect_args() -> dict:
    """Dialect-specific connection args for SQLite or Neon PostgreSQL."""
    if settings.is_sqlite:
        return {"check_same_thread": False}
    return {
        "sslmode": "require",
        "connect_timeout": settings.db_connect_timeout,
    }


def _create_db_engine() -> Engine:
    if settings.is_sqlite:
        return create_engine(
            settings.sqlalchemy_database_url,
            echo=settings.debug,
            connect_args=_build_connect_args(),
            future=True,
        )
    return create_engine(
        settings.sqlalchemy_database_url,
        # QueuePool: small, stable pool suitable for Neon pooler endpoint
        poolclass=QueuePool,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_pre_ping=True,
        pool_recycle=settings.db_pool_recycle,
        pool_timeout=settings.db_pool_timeout,
        echo=settings.debug,
        connect_args=_build_connect_args(),
        future=True,
    )


engine: Engine = _create_db_engine()

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False,
)


@event.listens_for(engine, "connect")
def _on_connect(dbapi_connection, connection_record) -> None:
    """Enable SQLite foreign keys and log connections (debug only)."""
    if settings.is_sqlite:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
    if settings.debug:
        logger.debug("New database connection established")


@event.listens_for(engine, "checkout")
def _on_checkout(dbapi_connection, connection_record, connection_proxy) -> None:
    """pool_pre_ping runs before checkout; useful hook for future metrics."""
    pass


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency: yields a DB session, commits on success, rolls back on error.
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Database session rolled back due to error")
        raise
    finally:
        db.close()


def dispose_engine() -> None:
    """Release all pooled connections on application shutdown."""
    engine.dispose()
    logger.info("Database engine disposed")
