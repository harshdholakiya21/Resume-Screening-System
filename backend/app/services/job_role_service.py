from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.job_role import JobRole


class JobRoleService:
    def __init__(self, db: Session):
        self.db = db

    def count(self, employment_type: str | None = None) -> int:
        query = select(func.count(JobRole.id))
        if employment_type:
            query = query.where(JobRole.employment_type == employment_type)
        return self.db.scalar(query) or 0

    def list_job_roles(
        self,
        skip: int = 0,
        limit: int = 100,
        employment_type: str | None = None,
        company_id: int | None = None,
    ) -> tuple[list[tuple[JobRole, str | None]], int]:
        total_query = select(func.count(JobRole.id))
        if employment_type:
            total_query = total_query.where(JobRole.employment_type == employment_type)
        if company_id:
            total_query = total_query.where(JobRole.company_id == company_id)
        total = self.db.scalar(total_query) or 0

        query = (
            select(JobRole, Company.name)
            .join(Company, Company.id == JobRole.company_id)
            .order_by(JobRole.created_at.desc())
            .offset(skip)
            .limit(min(limit, 500))
        )
        if employment_type:
            query = query.where(JobRole.employment_type == employment_type)
        if company_id:
            query = query.where(JobRole.company_id == company_id)

        rows = self.db.execute(query).all()
        return rows, total

    def get_by_id(self, job_role_id: int) -> JobRole | None:
        return self.db.get(JobRole, job_role_id)
