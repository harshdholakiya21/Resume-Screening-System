"""
Screening templates router — browse hiring dataset and activate screening roles.

Recruiters pick Company + Role from the preloaded dataset instead of posting jobs publicly.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.job import JobResponse
from app.schemas.screening_template import (
    ActivateTemplateResponse,
    ScreeningTemplateListResponse,
    ScreeningTemplatePreview,
    ScreeningTemplateStats,
)
from app.services.screening_template_service import ScreeningTemplateService

router = APIRouter()


def get_template_service(db: Session = Depends(get_db)) -> ScreeningTemplateService:
    return ScreeningTemplateService(db)


@router.get("/stats", response_model=ScreeningTemplateStats)
def template_dataset_stats(service: ScreeningTemplateService = Depends(get_template_service)):
    """Scale of the preloaded hiring intelligence dataset."""
    return ScreeningTemplateStats(**service.dataset_stats())


@router.get("/roles", response_model=ScreeningTemplateListResponse)
def search_screening_templates(
    q: str | None = Query(None, description="Search role title, company, or location"),
    company_id: int | None = Query(None),
    employment_type: str | None = Query(
        None, description="intern | full_time_fresher | professional | misc"
    ),
    domain: str | None = Query(None, description="Filter by domain keyword in title/sheet"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    service: ScreeningTemplateService = Depends(get_template_service),
):
    """
    Browse dataset roles as AI screening templates.

    Each item shows company, role, expected skills (ontology-normalised preview),
    domain profile, and experience — without creating a screening Job yet.
    """
    items, total = service.search_templates(
        q=q,
        company_id=company_id,
        employment_type=employment_type,
        domain=domain,
        skip=skip,
        limit=limit,
    )
    return ScreeningTemplateListResponse(
        total=total,
        skip=skip,
        limit=limit,
        items=[ScreeningTemplatePreview(**i) for i in items],
    )


@router.get("/roles/{job_role_id}", response_model=ScreeningTemplatePreview)
def get_screening_template(
    job_role_id: int,
    service: ScreeningTemplateService = Depends(get_template_service),
):
    preview = service.get_template_preview(job_role_id)
    if not preview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    return ScreeningTemplatePreview(**preview)


@router.post("/roles/{job_role_id}/activate", response_model=ActivateTemplateResponse)
def activate_screening_template(
    job_role_id: int,
    service: ScreeningTemplateService = Depends(get_template_service),
):
    """
    Turn a dataset role into an active screening requirement (`Job`).

    Idempotent per template: re-activating returns the existing screening Job.
    Skills are ontology-normalised before matching.
    """
    result = service.activate_template(job_role_id)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    job, created, preview = result
    return ActivateTemplateResponse(
        job=JobResponse.model_validate(job),
        created=created,
        template=ScreeningTemplatePreview(**preview),
    )
