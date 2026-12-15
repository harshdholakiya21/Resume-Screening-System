"""
Jobs router — CRUD + AI-powered JD intelligence parsing.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.job import (
    JobCreate,
    JobIntelligenceSchema,
    JobParseRequest,
    JobResponse,
    JobUpdate,
)
from app.services.job_service import JobService
from app.services.jd_intelligence import get_jd_parser

router = APIRouter()


def get_job_service(db: Session = Depends(get_db)) -> JobService:
    return JobService(db)


@router.get("", response_model=List[JobResponse])
def list_jobs(
    active_only: bool = True,
    service: JobService = Depends(get_job_service),
):
    return service.list_jobs(active_only=active_only)


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: int, service: JobService = Depends(get_job_service)):
    job = service.get_by_id(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, service: JobService = Depends(get_job_service)):
    return service.create_job(payload)


@router.patch("/{job_id}", response_model=JobResponse)
def update_job(
    job_id: int,
    payload: JobUpdate,
    service: JobService = Depends(get_job_service),
):
    job = service.update_job(job_id, payload)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: int, service: JobService = Depends(get_job_service)):
    if not service.delete_job(job_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")


@router.post("/parse-jd", response_model=JobIntelligenceSchema)
def parse_job_description(payload: JobParseRequest):
    """
    AI-powered JD parser.

    Accepts raw job description text and returns structured requirements
    (required skills, preferred skills, domains, experience, education, certs).
    The recruiter can review the output and use it to pre-populate a new job posting.

    Does NOT persist — call POST /jobs to save.
    """
    parser = get_jd_parser()
    result = parser.parse(payload.jd_text)
    return JobIntelligenceSchema(
        required_skills=result.required_skills,
        preferred_skills=result.preferred_skills,
        optional_skills=result.optional_skills,
        domains=result.domains,
        responsibilities=result.responsibilities,
        education_requirements=result.education_requirements,
        certification_requirements=result.certification_requirements,
        min_experience_years=result.min_experience_years,
        domain_profile=result.domain_profile,
        ontology_version=result.ontology_version,
    )


@router.post("/{job_id}/parse-jd", response_model=JobResponse)
def apply_jd_intelligence_to_job(
    job_id: int,
    payload: JobParseRequest,
    service: JobService = Depends(get_job_service),
):
    """
    Parse a JD and apply the extracted intelligence to an existing job posting.

    Overwrites required_skills, preferred_skills, domains, etc. from the parsed JD.
    """
    job = service.get_by_id(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    job.jd_raw_text = payload.jd_text
    parser = get_jd_parser()
    parsed = parser.parse(payload.jd_text)
    return service.apply_jd_intelligence(job, parsed)
