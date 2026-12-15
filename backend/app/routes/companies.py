from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.company import CompanyListResponse, CompanyResponse
from app.services.company_service import CompanyService

router = APIRouter()


def get_company_service(db: Session = Depends(get_db)) -> CompanyService:
    return CompanyService(db)


@router.get("", response_model=CompanyListResponse)
def list_companies(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    q: str | None = Query(None, description="Search company name"),
    service: CompanyService = Depends(get_company_service),
):
    items, total = service.list_companies(skip=skip, limit=limit, q=q)
    return CompanyListResponse(
        total=total,
        skip=skip,
        limit=limit,
        items=items,
    )


@router.get("/{company_id}", response_model=CompanyResponse)
def get_company(
    company_id: int,
    service: CompanyService = Depends(get_company_service),
):
    company = service.get_by_id(company_id)
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found")
    return company
