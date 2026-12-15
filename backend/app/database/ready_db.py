"""
One-shot database readiness: create all tables + seed Excel hiring data.

Run from backend/:
    python -m app.database.ready_db

Options:
    --skip-seed     Only create tables, do not run ETL
    --reset-trends  Rebuild skill_trends during seed
"""

import argparse
import logging
import sys

from app.database.init_db import check_database_connection, create_tables
from app.etl.seed_jobs import run_etl

logger = logging.getLogger(__name__)


def ready_database(
    skip_seed: bool = False,
    reset_trends: bool = False,
    verbose: bool = False,
    if_empty: bool = False,
) -> int:
    """
    Prepare DB for the app:
    1. Verify connection
    2. Create all tables (core + ETL)
    3. Ingest full IT Companies hiring Excel dataset (unless skipped or already populated with --if-empty)
    """
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )

    logger.info("=== DATABASE READY: START ===")

    if not check_database_connection():
        logger.error("Cannot reach database — check DATABASE_URL in .env")
        return 1

    create_tables()
    logger.info("All tables created/verified")

    if skip_seed:
        logger.info("=== DATABASE READY: TABLES ONLY (seed skipped) ===")
        return 0

    if if_empty:
        from sqlalchemy import func, select
        from app.database.session import SessionLocal
        from app.models.job_role import JobRole

        with SessionLocal() as db:
            existing_count = db.scalar(select(func.count(JobRole.id))) or 0
        if existing_count > 0:
            logger.info(
                "=== DATABASE READY: SKIPPED SEED (%d job_roles already present) ===",
                existing_count,
            )
            return 0

    stats = run_etl(reset_trends=reset_trends, verbose=verbose)
    logger.info("=== DATABASE READY: COMPLETE === %s", stats.summary())
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create tables and seed all hiring Excel data")
    parser.add_argument("--skip-seed", action="store_true", help="Only create tables")
    parser.add_argument(
        "--if-empty",
        action="store_true",
        help="Only run ETL seed when job_roles table is empty",
    )
    parser.add_argument("--reset-trends", action="store_true", help="Rebuild skill_trends")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    try:
        return ready_database(
            skip_seed=args.skip_seed,
            reset_trends=args.reset_trends,
            verbose=args.verbose,
            if_empty=args.if_empty,
        )
    except Exception:
        logger.exception("Database ready failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
