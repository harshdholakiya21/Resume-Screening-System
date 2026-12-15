from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.job_role import JobRoleListResponse, JobRoleResponse
from app.services.job_role_service import JobRoleService

router = APIRouter()


def get_job_role_service(db: Session = Depends(get_db)) -> JobRoleService:
    return JobRoleService(db)


@router.get("", response_model=JobRoleListResponse)
def list_job_roles(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    employment_type: str | None = Query(None, description="intern, full_time_fresher, professional, misc"),
    company_id: int | None = Query(None),
    service: JobRoleService = Depends(get_job_role_service),
):
    rows, total = service.list_job_roles(
        skip=skip,
        limit=limit,
        employment_type=employment_type,
        company_id=company_id,
    )
    items = [
        JobRoleResponse(
            id=role.id,
            company_id=role.company_id,
            company_name=company_name,
            title=role.title,
            employment_type=role.employment_type,
            source_sheet=role.source_sheet,
            location=role.location,
            experience=role.experience,
            required_skills=role.required_skills or [],
            job_link=role.job_link,
            posted_date=role.posted_date,
            status=role.status,
            is_active=role.is_active,
            created_at=role.created_at,
        )
        for role, company_name in rows
    ]
    return JobRoleListResponse(total=total, skip=skip, limit=limit, items=items)


@router.get("/{job_role_id}", response_model=JobRoleResponse)
def get_job_role(
    job_role_id: int,
    service: JobRoleService = Depends(get_job_role_service),
):
    role = service.get_by_id(job_role_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job role not found")
    company_name = role.company.name if role.company else None
    return JobRoleResponse(
        id=role.id,
        company_id=role.company_id,
        company_name=company_name,
        title=role.title,
        employment_type=role.employment_type,
        source_sheet=role.source_sheet,
        location=role.location,
        experience=role.experience,
        required_skills=role.required_skills or [],
        job_link=role.job_link,
        posted_date=role.posted_date,
        status=role.status,
        is_active=role.is_active,
        created_at=role.created_at,
    )
