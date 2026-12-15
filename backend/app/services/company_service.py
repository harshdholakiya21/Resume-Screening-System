from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.company import Company


class CompanyService:
    def __init__(self, db: Session):
        self.db = db

    def count(self) -> int:
        return self.db.scalar(select(func.count(Company.id))) or 0

    def list_companies(
        self,
        skip: int = 0,
        limit: int = 100,
        q: str | None = None,
    ) -> tuple[list[Company], int]:
        base = select(Company)
        if q and q.strip():
            pattern = f"%{q.strip()}%"
            base = base.where(
                Company.name.ilike(pattern) | Company.normalized_name.ilike(pattern)
            )

        total = self.db.scalar(select(func.count()).select_from(base.subquery())) or 0
        query = base.order_by(Company.name.asc()).offset(skip).limit(min(limit, 500))
        items = list(self.db.execute(query).scalars().all())
        return items, total

    def get_by_id(self, company_id: int) -> Company | None:
        return self.db.get(Company, company_id)
