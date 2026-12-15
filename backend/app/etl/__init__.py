"""
Excel ETL package for IT hiring dataset ingestion.

Pipeline: excel_loader → transformers → validators → seed_jobs (persist)

Run: python -m app.etl.seed_jobs
"""


def run_etl(*args, **kwargs):
    """Lazy import avoids circular load when executing seed_jobs as __main__."""
    from app.etl.seed_jobs import run_etl as _run_etl

    return _run_etl(*args, **kwargs)


__all__ = ["run_etl"]
