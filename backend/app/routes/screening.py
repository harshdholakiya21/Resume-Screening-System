"""
Screening router — single, bulk, and ranked candidate endpoints.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.screening import (
    BulkScreeningRequest,
    BulkScreeningResponse,
    CandidateRankEntry,
    JobRankingResponse,
    ScreeningRequest,
    ScreeningResponse,
)
from app.schemas.auto_screening import (
    AutoScreenMatchSchema,
    AutoScreenResponse,
    ScreeningRoleOptionSchema,
)
from app.services.auto_screening_service import AutoScreeningService
from app.services.screening_service import ScreeningService
from app.services.screening_template_service import ScreeningTemplateService

router = APIRouter()


def get_screening_service(db: Session = Depends(get_db)) -> ScreeningService:
    return ScreeningService(db)


def get_auto_screen_service(db: Session = Depends(get_db)) -> AutoScreeningService:
    return AutoScreeningService(db)


@router.get("/role-options", response_model=List[ScreeningRoleOptionSchema])
def list_screening_role_options(
    limit: int = Query(default=80, ge=1, le=200),
    service: AutoScreeningService = Depends(get_auto_screen_service),
):
    """All screening roles: activated jobs + dataset templates (company roles)."""
    return [ScreeningRoleOptionSchema(**o) for o in service.list_screening_role_options(limit)]


@router.post("/role-options/{job_role_id}/activate")
def activate_role_for_screening(
    job_role_id: int,
    db: Session = Depends(get_db),
):
    """Activate a dataset template and return job_id for screening."""
    tpl = ScreeningTemplateService(db)
    result = tpl.activate_template(job_role_id)
    if not result:
        raise HTTPException(status_code=404, detail="Role not found")
    job, created, _ = result
    return {"job_id": job.id, "created": created, "label": job.title}


@router.post("/auto-screen/{resume_id}", response_model=AutoScreenResponse)
def auto_screen_resume(
    resume_id: int,
    limit: int = Query(default=8, ge=1, le=15),
    service: AutoScreeningService = Depends(get_auto_screen_service),
):
    """Re-run AI auto-screen for an uploaded resume against dataset roles."""
    data = service.auto_screen_resume(resume_id, semantic_limit=limit)
    if not data:
        raise HTTPException(status_code=404, detail="Resume not found")
    audit = data.get("domain_routing_audit")
    return AutoScreenResponse(
        resume_id=data["resume_id"],
        screened_roles=data["screened_roles"],
        matches=[AutoScreenMatchSchema(**m) for m in data["matches"]],
        domain_routing_audit=audit,
        processing_ms=data.get("processing_ms"),
    )


@router.post("/run", response_model=ScreeningResponse, status_code=status.HTTP_201_CREATED)
def run_screening(
    payload: ScreeningRequest,
    service: ScreeningService = Depends(get_screening_service),
):
    """
    Screen a single resume against a job posting.

    Runs the full semantic matching pipeline and upserts the result
    (re-screening the same resume/job pair refreshes the existing record).
    """
    result = service.screen_resume(
        payload.resume_id,
        payload.job_id,
        payload.domain_profile,
    )
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume or job not found",
        )
    return result


@router.post("/bulk", response_model=BulkScreeningResponse, status_code=status.HTTP_201_CREATED)
def bulk_screening(
    payload: BulkScreeningRequest,
    service: ScreeningService = Depends(get_screening_service),
):
    """
    Screen multiple candidates against a single job posting in one request.

    Returns a summary of screened / failed counts plus all individual results.
    Failed items (e.g. resume not found) are reported in the errors list but
    do not abort the whole batch.
    """
    return service.bulk_screen(
        job_id=payload.job_id,
        resume_ids=payload.resume_ids,
        domain_profile=payload.domain_profile,
    )


@router.get("/job/{job_id}", response_model=List[ScreeningResponse])
def list_screening_results(
    job_id: int,
    service: ScreeningService = Depends(get_screening_service),
):
    """Return all screening results for a job, ordered by score descending."""
    return service.get_results_for_job(job_id)


@router.get(
    "/job/{job_id}/candidate/{resume_id}",
    response_model=CandidateRankEntry,
)
def get_candidate_screening_report(
    job_id: int,
    resume_id: int,
    service: ScreeningService = Depends(get_screening_service),
):
    """
    Full screening report for one candidate on a role.

    Used when navigating from Candidates → AI Screening. Creates the screening
    row via semantic match if it does not exist yet.
    """
    entry = service.get_or_screen_candidate(job_id, resume_id)
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume or job not found",
        )
    return entry


@router.get("/job/{job_id}/ranking", response_model=JobRankingResponse)
def get_job_ranking(
    job_id: int,
    min_score: float = Query(default=0.0, ge=0, le=100),
    domain: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    service: ScreeningService = Depends(get_screening_service),
):
    """
    Recruiter-grade ranked candidate list for a job.

    Returns candidates ranked by overall match score with full score breakdowns,
    shortlist flags, and per-candidate recommendations.

    Filters:
      - min_score: only include candidates at or above this score
      - domain: filter by candidate's detected resume domain
      - limit: cap on returned candidates (default 50)
    """
    ranking = service.get_ranked_candidates(
        job_id=job_id,
        min_score=min_score,
        domain_filter=domain,
        limit=limit,
    )
    if not ranking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return ranking
