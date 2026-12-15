import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.resume import (
    ResumeAchievementDBSchema,
    ResumeCertificationDBSchema,
    ResumeDomainDBSchema,
    ResumeEducationDBSchema,
    ResumeExperienceDBSchema,
    ResumeProjectDBSchema,
    ResumeResponse,
    ResumeSkillDBSchema,
    ResumeUploadResponse,
)
from app.services.auto_screening_service import AutoScreeningService
from app.services.resume_service import ResumeService
from app.utils.exceptions import (
    CorruptedFileError,
    FileTooLargeError,
    ResumeProcessingError,
    UnsupportedFileTypeError,
)

logger = logging.getLogger(__name__)
router = APIRouter()


def get_resume_service(db: Session = Depends(get_db)) -> ResumeService:
    return ResumeService(db)


def _resume_to_response(resume, service: ResumeService) -> ResumeResponse:
    """Map hybrid ORM (root + normalized children) → API schema."""
    return ResumeResponse(
        id=resume.id,
        candidate_name=resume.candidate_name,
        email=resume.email,
        phone=resume.phone,
        location=resume.location,
        linkedin_url=resume.linkedin_url,
        github_url=resume.github_url,
        portfolio_url=resume.portfolio_url,
        summary=resume.summary,
        confidence_score=resume.confidence_score,
        domains=resume.domains or [],
        original_filename=resume.original_filename,
        file_type=resume.file_type,
        file_path=resume.file_path,
        page_count=resume.page_count,
        status=resume.status,
        extracted_skills=resume.extracted_skills or [],
        extracted_details=service.get_extracted_details_schema(resume),
        metadata_=resume.metadata_,
        uploaded_at=resume.uploaded_at,
        created_at=resume.created_at,
        education=[ResumeEducationDBSchema.model_validate(e) for e in resume.education_records],
        experience=[ResumeExperienceDBSchema.model_validate(e) for e in resume.experience_records],
        projects=[ResumeProjectDBSchema.model_validate(p) for p in resume.project_records],
        certifications=[
            ResumeCertificationDBSchema.model_validate(c) for c in resume.certification_records
        ],
        achievements=[
            ResumeAchievementDBSchema.model_validate(a) for a in resume.achievement_records
        ],
        skills=[ResumeSkillDBSchema.model_validate(s) for s in resume.skill_records],
        domain_records=[
            ResumeDomainDBSchema.model_validate(d) for d in resume.domain_records
        ],
    )


@router.get("", response_model=List[ResumeResponse])
def list_resumes(service: ResumeService = Depends(get_resume_service)):
    return [_resume_to_response(r, service) for r in service.list_resumes()]


@router.get("/{resume_id}", response_model=ResumeResponse)
def get_resume(resume_id: int, service: ResumeService = Depends(get_resume_service)):
    resume = service.get_by_id(resume_id)
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return _resume_to_response(resume, service)


@router.post("/upload", response_model=ResumeUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(..., description="PDF or DOCX resume file"),
    candidate_name: Optional[str] = Form(None),
    email: Optional[str] = Form(None),
    service: ResumeService = Depends(get_resume_service),
):
    try:
        result = await service.upload_resume(file, candidate_name, email)
    except UnsupportedFileTypeError as exc:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=exc.message)
    except FileTooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=exc.message)
    except CorruptedFileError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.message)
    except ResumeProcessingError as exc:
        logger.error("Resume processing error: %s", exc.message)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message)

    resume = result.resume
    extracted = ResumeService._details_to_schema(result.extracted_details)

    # AI-first: auto-screen against dataset company roles (no manual job pick)
    auto_matches: list = []
    auto_ms = None
    domain_audit = None
    try:
        auto = AutoScreeningService(service.db).auto_screen_resume(
            resume.id,
            semantic_limit=8,
            persist=True,
        )
        if auto:
            auto_matches = auto.get("matches") or []
            auto_ms = auto.get("processing_ms")
            domain_audit = auto.get("domain_routing_audit")
    except Exception as exc:
        logger.warning("Auto-screen after upload failed resume_id=%s: %s", resume.id, exc)

    return ResumeUploadResponse(
        resume_id=resume.id,
        filename=resume.original_filename,
        text_preview=result.text_preview,
        pages=result.pages,
        status=resume.status,
        extracted_details=extracted,
        auto_screen_matches=auto_matches,
        auto_screen_ms=auto_ms,
        domain_routing_audit=domain_audit,
    )


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: int, service: ResumeService = Depends(get_resume_service)):
    deleted = service.delete_resume(resume_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
