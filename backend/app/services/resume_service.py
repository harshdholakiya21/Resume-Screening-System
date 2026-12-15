"""
Resume upload and parsing service.

Workflow:
  1. Validate file → save → parse → clean text
  2. Resume Intelligence Engine extraction
  3. Hybrid persist: resumes row + normalized child tables + JSONB snapshot
"""

import logging
from pathlib import Path
from typing import List, Optional
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.models.resume import Resume
from app.schemas.resume import ExtractedResumeDetailsSchema
from app.services.resume_persistence import apply_intelligence_to_resume
from app.utils.exceptions import ResumeProcessingError
from app.utils.file_validator import validate_upload_file
from app.utils.resume_details_extractor import ExtractedResumeDetails, ResumeDetailsExtractor
from app.utils.resume_parser import parse_resume_file
from app.utils.text_cleaner import build_text_preview, preprocess_resume_text

logger = logging.getLogger(__name__)
settings = get_settings()

_RESUME_LOAD_OPTIONS = (
    selectinload(Resume.education_records),
    selectinload(Resume.experience_records),
    selectinload(Resume.project_records),
    selectinload(Resume.certification_records),
    selectinload(Resume.achievement_records),
    selectinload(Resume.skill_records),
    selectinload(Resume.domain_records),
)


class ResumeUploadResult:
    def __init__(
        self,
        resume: Resume,
        text_preview: str,
        pages: int,
        extracted_details: ExtractedResumeDetails,
    ):
        self.resume = resume
        self.text_preview = text_preview
        self.pages = pages
        self.extracted_details = extracted_details


class ResumeService:
    def __init__(self, db: Session):
        self.db = db
        self.details_extractor = ResumeDetailsExtractor()

    def list_resumes(self, skip: int = 0, limit: int = 50) -> List[Resume]:
        result = self.db.execute(
            select(Resume)
            .options(*_RESUME_LOAD_OPTIONS)
            .offset(skip)
            .limit(limit)
            .order_by(Resume.created_at.desc())
        )
        return list(result.scalars().unique().all())

    def get_by_id(self, resume_id: int) -> Optional[Resume]:
        return self.db.execute(
            select(Resume).where(Resume.id == resume_id).options(*_RESUME_LOAD_OPTIONS)
        ).scalar_one_or_none()

    @staticmethod
    def _details_to_schema(details: ExtractedResumeDetails) -> ExtractedResumeDetailsSchema:
        return ExtractedResumeDetailsSchema.model_validate(details.to_dict())

    @staticmethod
    def _normalize_extracted_details_raw(raw: dict) -> dict:
        """Coerce legacy JSONB where skills was stored as a flat list."""
        data = dict(raw)
        skills = data.get("skills")
        if isinstance(skills, list):
            data["skills"] = {
                "tools": [str(s).strip() for s in skills if s and str(s).strip()]
            }
        elif skills is None and isinstance(data.get("skills_flat"), list):
            data["skills"] = {
                "tools": [
                    str(s).strip()
                    for s in data["skills_flat"]
                    if s and str(s).strip()
                ]
            }
        return data

    @staticmethod
    def get_extracted_details_schema(resume: Resume) -> Optional[ExtractedResumeDetailsSchema]:
        raw = resume.extracted_details or (resume.metadata_ or {}).get("extracted_details")
        if not raw:
            return None
        if isinstance(raw, dict):
            raw = ResumeService._normalize_extracted_details_raw(raw)
        return ExtractedResumeDetailsSchema.model_validate(raw)

    def _merge_contact_fields(
        self,
        details: ExtractedResumeDetails,
        candidate_name: Optional[str],
        email: Optional[str],
    ) -> None:
        if not details.intelligence:
            if candidate_name:
                details.full_name = candidate_name.strip()
            if email:
                details.email = email.strip().lower()
            return
        p = details.intelligence.personal_info
        if candidate_name:
            p.full_name = candidate_name.strip()
            details.full_name = p.full_name
        if email:
            p.email = email.strip().lower()
            details.email = p.email

    async def upload_resume(
        self,
        file: UploadFile,
        candidate_name: Optional[str] = None,
        email: Optional[str] = None,
    ) -> ResumeUploadResult:
        original_filename = file.filename or "resume"
        content = await file.read()

        try:
            suffix, file_type = validate_upload_file(file, content)
        except ResumeProcessingError:
            raise
        except Exception as exc:
            logger.exception("Unexpected validation error")
            raise ResumeProcessingError(str(exc)) from exc

        upload_dir = Path(settings.resume_upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        saved_name = f"{uuid4()}{suffix}"
        file_path = upload_dir / saved_name

        try:
            file_path.write_bytes(content)
            parse_result = parse_resume_file(file_path, file_type)
            cleaned_text, preprocess_report = preprocess_resume_text(parse_result.text)

            details = self.details_extractor.extract(cleaned_text)
            self._merge_contact_fields(details, candidate_name, email)

            parse_meta = {
                "parser_used": parse_result.parser_used,
                "file_size_bytes": len(content),
                "text_length": len(cleaned_text),
                "preprocessing": preprocess_report.to_dict(),
            }

            resume = Resume(
                original_filename=original_filename,
                file_type=file_type,
                file_path=str(file_path),
                page_count=parse_result.pages,
                status="uploaded",
                raw_text=cleaned_text,
                resume_text=cleaned_text,
            )

            if details.intelligence:
                apply_intelligence_to_resume(resume, details.intelligence, parse_meta)
            else:
                resume.candidate_name = details.full_name
                resume.email = details.email
                resume.phone = details.phone
                resume.extracted_skills = details.skills
                resume.extracted_details = details.to_dict()
                resume.metadata_ = {**parse_meta, "extracted_details": details.to_dict()}

            self.db.add(resume)
            self.db.flush()
            self.db.refresh(resume)

            preview = build_text_preview(
                cleaned_text, max_chars=settings.resume_text_preview_chars
            )
            logger.info(
                "Resume persisted id=%s skills=%d exp=%d",
                resume.id,
                len(resume.skill_records),
                len(resume.experience_records),
            )
            return ResumeUploadResult(
                resume=resume,
                text_preview=preview,
                pages=parse_result.pages,
                extracted_details=details,
            )

        except ResumeProcessingError:
            if file_path.exists():
                file_path.unlink(missing_ok=True)
            raise
        except Exception as exc:
            if file_path.exists():
                file_path.unlink(missing_ok=True)
            logger.exception("Resume upload failed for %s", original_filename)
            raise ResumeProcessingError(f"Failed to process resume: {exc}") from exc

    def delete_resume(self, resume_id: int) -> bool:
        resume = self.get_by_id(resume_id)
        if not resume:
            return False
        path = Path(resume.file_path)
        if path.exists():
            path.unlink(missing_ok=True)
        self.db.delete(resume)
        return True
