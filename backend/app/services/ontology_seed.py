"""
Seed PostgreSQL master_skills from in-memory MIND ontology cache.

Run on startup when ontology_auto_seed=true, or via CLI:
  python -m app.services.ontology_seed
"""

from __future__ import annotations

import logging

from sqlalchemy import func, select

from app.database.session import SessionLocal
from app.models.master_skill import MasterSkill
from app.ontology.service import get_ontology_cache, init_ontology, is_ontology_ready

logger = logging.getLogger(__name__)


def seed_master_skills_if_empty(batch_size: int = 1000) -> int:
    """
    Bulk-insert master_skills when table is empty.
    Returns number of rows inserted.
    """
    if not is_ontology_ready():
        init_ontology()

    cache = get_ontology_cache()
    db = SessionLocal()
    try:
        count = db.scalar(select(func.count()).select_from(MasterSkill)) or 0
        if count > 0:
            logger.info("master_skills already has %d rows — skip seed", count)
            return 0

        rows = [
            MasterSkill(**record.to_master_skill_row())
            for record in cache.canonical_index.values()
        ]
        inserted = 0
        for i in range(0, len(rows), batch_size):
            batch = rows[i : i + batch_size]
            db.add_all(batch)
            db.commit()
            inserted += len(batch)
            logger.info("Seeded master_skills: %d / %d", inserted, len(rows))

        return inserted
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_ontology()
    n = seed_master_skills_if_empty()
    print(f"Inserted {n} master_skills rows")
