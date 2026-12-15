from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.company import Company
from app.models.job import Job
from app.models.job_role import JobRole
from app.models.resume import Resume
from app.models.skill_trend import SkillTrend
from app.schemas.analytics import DatabaseStatsResponse
from app.services.intelligence_analytics import IntelligenceAnalyticsService

router = APIRouter()


@router.get("/stats", response_model=DatabaseStatsResponse)
def database_stats(db: Session = Depends(get_db)):
    """Quick verification of ETL-loaded hiring data vs app tables."""
    companies = db.scalar(select(func.count()).select_from(Company)) or 0
    job_roles = db.scalar(select(func.count()).select_from(JobRole)) or 0
    skill_trends = db.scalar(select(func.count()).select_from(SkillTrend)) or 0
    jobs = db.scalar(select(func.count()).select_from(Job)) or 0
    resumes = db.scalar(select(func.count()).select_from(Resume)) or 0

    return DatabaseStatsResponse(
        companies=companies,
        job_roles=job_roles,
        skill_trends=skill_trends,
        jobs=jobs,
        resumes=resumes,
        excel_rows_ingested_note=(
            "Excel had ~3730 rows; after dedupe: ~2160 job_roles and ~1268 unique companies."
        ),
    )


@router.get("/intelligence")
def intelligence_dashboard(db: Session = Depends(get_db)):
    """
    Recruiter analytics: skill frequencies, domain distributions, ontology usage.
    """
    return IntelligenceAnalyticsService(db).dashboard_snapshot()
