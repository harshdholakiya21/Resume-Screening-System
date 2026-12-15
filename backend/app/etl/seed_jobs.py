"""
ETL seed command — Stage 4: load → transform → validate → persist.

Run from backend directory:
    python -m app.etl.seed_jobs

Optional flags:
    --dry-run       Parse and validate without DB writes
    --reset-trends  Rebuild skill_trends from scratch
"""

import argparse
import logging
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.init_db import check_database_connection, create_tables
from app.database.session import SessionLocal
from app.etl.excel_loader import ExcelLoader
from app.etl.transformers import normalize_company_name, transform_row
from app.etl.types import ETLStats, NormalizedJobRecord
from app.etl.validators import validate_record
from app.models.company import Company
from app.models.job_role import JobRole
from app.models.skill_trend import SkillTrend

logger = logging.getLogger(__name__)


def _setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )


def _get_or_create_company(
    session: Session,
    cache: dict[str, Company],
    name: str,
    stats: ETLStats,
) -> Company:
    normalized = normalize_company_name(name).lower()
    if normalized in cache:
        stats.companies_reused += 1
        return cache[normalized]

    if normalized in cache:
        stats.companies_reused += 1
        return cache[normalized]

    company = Company(name=name, normalized_name=normalized)
    session.add(company)
    session.flush()
    cache[normalized] = company
    stats.companies_inserted += 1
    return company


def _upsert_job_role(
    session: Session,
    record: NormalizedJobRecord,
    company: Company,
    stats: ETLStats,
    existing_by_hash: dict[str, JobRole],
) -> None:
    existing = existing_by_hash.get(record.dedupe_hash)

    if existing:
        stats.rows_duplicate += 1
        existing.required_skills = record.required_skills
        existing.location = record.location
        existing.experience = record.experience
        existing.job_link = record.job_link
        existing.posted_date = record.posted_date
        existing.status = record.status
        existing.raw_metadata = record.raw_metadata
        stats.job_roles_updated += 1
        return

    job_role = JobRole(
        company_id=company.id,
        title=record.job_role,
        employment_type=record.employment_type,
        source_sheet=record.source_sheet,
        location=record.location,
        experience=record.experience,
        required_skills=record.required_skills,
        job_link=record.job_link,
        posted_date=record.posted_date,
        status=record.status,
        dedupe_hash=record.dedupe_hash,
        raw_metadata=record.raw_metadata,
    )
    session.add(job_role)
    existing_by_hash[record.dedupe_hash] = job_role
    stats.job_roles_inserted += 1


def _aggregate_skill_trends(
    valid_records: list[NormalizedJobRecord],
) -> dict[str, dict]:
    """
    Build analytics aggregates for SkillTrend upsert.

    Returns mapping: skill_name → {frequency, by_employment_type, by_sheet, companies}
    """
    aggregates: dict[str, dict] = defaultdict(
        lambda: {
            "frequency": 0,
            "by_employment_type": defaultdict(int),
            "by_sheet": defaultdict(int),
            "companies": defaultdict(int),
        }
    )

    for record in valid_records:
        for skill in record.required_skills:
            agg = aggregates[skill]
            agg["frequency"] += 1
            agg["by_employment_type"][record.employment_type] += 1
            agg["by_sheet"][record.source_sheet] += 1
            agg["companies"][record.company_name] += 1

    return aggregates


def _persist_skill_trends(
    session: Session,
    valid_records: list[NormalizedJobRecord],
    stats: ETLStats,
    reset: bool = False,
) -> None:
    if reset:
        session.execute(delete(SkillTrend))
        session.flush()
        logger.info("Cleared skill_trends for full rebuild")

    aggregates = _aggregate_skill_trends(valid_records)
    now = datetime.now(timezone.utc)

    for skill_name, agg in aggregates.items():
        trend = session.execute(
            select(SkillTrend).where(SkillTrend.skill_name == skill_name)
        ).scalar_one_or_none()

        by_type = dict(agg["by_employment_type"])
        by_sheet = dict(agg["by_sheet"])
        top_companies = sorted(
            agg["companies"].items(), key=lambda x: x[1], reverse=True
        )[:10]

        if trend:
            trend.frequency = agg["frequency"]
            trend.by_employment_type = by_type
            trend.by_sheet = by_sheet
            trend.top_companies = [{"company": c, "count": n} for c, n in top_companies]
            trend.last_seen_at = now
        else:
            session.add(
                SkillTrend(
                    skill_name=skill_name,
                    frequency=agg["frequency"],
                    by_employment_type=by_type,
                    by_sheet=by_sheet,
                    top_companies=[{"company": c, "count": n} for c, n in top_companies],
                    last_seen_at=now,
                )
            )
        stats.skills_indexed += 1


def run_etl(
    dataset_path: Path | None = None,
    dry_run: bool = False,
    reset_trends: bool = False,
    verbose: bool = False,
) -> ETLStats:
    """
    Execute full ETL pipeline against Neon PostgreSQL.

    1. Load Excel sheets
    2. Transform rows
    3. Validate
    4. Upsert Company / JobRole
    5. Aggregate SkillTrend analytics
    """
    _setup_logging(verbose)
    settings = get_settings()
    path = dataset_path or Path(settings.etl_dataset_path)
    stats = ETLStats()

    loader = ExcelLoader(path)
    valid_records: list[NormalizedJobRecord] = []
    seen_hashes: set[str] = set()

    logger.info("=== ETL START === dataset=%s dry_run=%s", path, dry_run)

    for raw in loader.iter_raw_rows():
        stats.rows_read += 1
        normalized = transform_row(raw)
        if not normalized:
            continue
        stats.rows_transformed += 1

        if normalized.dedupe_hash in seen_hashes:
            stats.rows_duplicate += 1
            continue
        seen_hashes.add(normalized.dedupe_hash)

        validation = validate_record(normalized)
        if not validation.is_valid:
            stats.rows_failed_validation += 1
            msg = (
                f"Sheet={normalized.source_sheet} row={normalized.row_index}: "
                f"{'; '.join(validation.errors)}"
            )
            stats.errors.append(msg)
            logger.warning("Validation failed: %s", msg)
            continue

        stats.rows_valid += 1
        valid_records.append(normalized)

    stats.sheets_processed = len(loader.sheets)
    logger.info(
        "Parse complete: read=%d transformed=%d valid=%d failed=%d dupes=%d",
        stats.rows_read,
        stats.rows_transformed,
        stats.rows_valid,
        stats.rows_failed_validation,
        stats.rows_duplicate,
    )

    if dry_run:
        logger.info("Dry run — skipping database writes")
        logger.info("=== ETL COMPLETE === %s", stats.summary())
        return stats

    if not check_database_connection():
        raise RuntimeError("Cannot connect to Neon PostgreSQL")

    create_tables()

    session = SessionLocal()
    company_cache: dict[str, Company] = {}

    try:
        # Preload companies and job roles to avoid per-row SELECT round-trips to Neon
        for company in session.execute(select(Company)).scalars():
            company_cache[company.normalized_name] = company

        existing_roles = session.execute(select(JobRole)).scalars().all()
        existing_by_hash = {role.dedupe_hash: role for role in existing_roles}
        logger.info(
            "Preloaded %d companies, %d existing job roles",
            len(company_cache),
            len(existing_by_hash),
        )

        batch_size = settings.etl_batch_size
        for i, record in enumerate(valid_records, start=1):
            company = _get_or_create_company(session, company_cache, record.company_name, stats)
            _upsert_job_role(session, record, company, stats, existing_by_hash)

            if i % batch_size == 0:
                session.commit()
                logger.info("Committed batch at %d job roles", i)

        _persist_skill_trends(session, valid_records, stats, reset=reset_trends)
        session.commit()
        logger.info("=== ETL COMPLETE === %s", stats.summary())
    except Exception:
        session.rollback()
        logger.exception("ETL failed — transaction rolled back")
        raise
    finally:
        session.close()

    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed job roles from IT hiring Excel dataset")
    parser.add_argument("--dry-run", action="store_true", help="Validate only, no DB writes")
    parser.add_argument("--reset-trends", action="store_true", help="Rebuild skill_trends table")
    parser.add_argument("--verbose", "-v", action="store_true", help="Debug logging")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=None,
        help="Override path to Excel workbook",
    )
    args = parser.parse_args(argv)

    try:
        run_etl(
            dataset_path=args.dataset,
            dry_run=args.dry_run,
            reset_trends=args.reset_trends,
            verbose=args.verbose,
        )
        return 0
    except FileNotFoundError as exc:
        logger.error("%s", exc)
        return 1
    except Exception as exc:
        logger.error("ETL aborted: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
