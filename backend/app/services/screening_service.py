"""
Screening service — AI-powered resume ↔ job matching with persistence.

Supports:
  - Single resume screening (upsert per resume/job pair)
  - Bulk screening (multiple resumes, one job)
  - Ranked candidate list for a job posting
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai_engine.matching.semantic_matcher import SemanticMatcher
from app.ai_engine.summarizer import ScreeningSummarizer
from app.config import get_settings
from app.models.resume import Resume
from app.models.screening import ScreeningResult
from app.schemas.screening import (
    BulkScreeningResponse,
    CandidateRankEntry,
    JobRankingResponse,
    ScreeningResponse,
)
from app.services.job_service import JobService
from app.services.matching_service import MatchingService
from app.services.candidate_profile_builder import build_candidate_profile
from app.services.resume_service import ResumeService

logger = logging.getLogger(__name__)
settings = get_settings()

# Score at or above this threshold gets a shortlist recommendation
_SHORTLIST_THRESHOLD = 70.0


class ScreeningService:
    def __init__(self, db: Session):
        self.db = db
        self.semantic_matcher = SemanticMatcher(threshold=settings.skill_match_threshold)
        self.summarizer = ScreeningSummarizer()
        self.resume_service = ResumeService(db)
        self.job_service = JobService(db)
        self.matching_service = MatchingService(db)

    # ------------------------------------------------------------------
    # Single resume screening (upsert — re-runs always produce fresh result)
    # ------------------------------------------------------------------

    def screen_resume(
        self,
        resume_id: int,
        job_id: int,
        domain_profile: Optional[str] = None,
    ) -> Optional[ScreeningResult]:
        resume = self.resume_service.get_by_id(resume_id)
        job = self.job_service.get_by_id(job_id)
        if not resume or not job:
            return None

        effective_domain = domain_profile or getattr(job, "domain_profile", None) or "software"

        if settings.use_semantic_matching:
            report = self.matching_service.match_profiles(resume, job, effective_domain)
            score = report.overall_score
            matched = report.matched_skills
            missing = report.missing_skills
            breakdown = {
                **report.score_breakdown,
                "score_components": report.score_components,
                "semantic": True,
                "inferred_strengths": report.inferred_strengths,
                "recommendations": report.recommendations,
                "gap_analysis": report.gap_analysis,
                "domain_alignment": report.score_breakdown.get("domain_alignment", 0),
                "preferred_matched": report.preferred_matched,
                "passes_threshold": report.passes_threshold,
                "required_direct_count": report.required_direct_count,
                "required_inferred_count": report.required_inferred_count,
            }
        else:
            score, matched, missing, breakdown = self.semantic_matcher.match_legacy(
                candidate_skills=resume.extracted_skills or [],
                required_skills=job.required_skills or [],
                preferred_skills=job.preferred_skills or [],
            )
            breakdown = {**breakdown, "semantic": False}

        if settings.use_semantic_matching:
            summary = self.summarizer.summarize_from_screening(resume, job, report)
        else:
            summary = self.summarizer.summarize(
                candidate_name=resume.candidate_name,
                match_score=score,
                matched_skills=matched,
                missing_skills=missing,
                job_title=job.title,
                resume=resume,
                job=job,
            )

        # Upsert: delete previous result for this (resume, job) pair
        existing = self.db.execute(
            select(ScreeningResult).where(
                ScreeningResult.resume_id == resume_id,
                ScreeningResult.job_id == job_id,
            )
        ).scalar_one_or_none()
        if existing:
            self.db.delete(existing)
            self.db.flush()

        result = ScreeningResult(
            resume_id=resume.id,
            job_id=job.id,
            match_score=score,
            matched_skills=matched,
            missing_skills=missing,
            ai_summary=summary,
            skill_breakdown=breakdown,
        )
        self.db.add(result)
        self.db.flush()
        self.db.refresh(result)
        return result

    # ------------------------------------------------------------------
    # Bulk screening
    # ------------------------------------------------------------------

    def bulk_screen(
        self,
        job_id: int,
        resume_ids: List[int],
        domain_profile: Optional[str] = None,
    ) -> BulkScreeningResponse:
        """Screen multiple resumes against one job in a single request."""
        results = []
        errors = []

        for rid in resume_ids:
            try:
                sr = self.screen_resume(rid, job_id, domain_profile)
                if sr:
                    results.append(ScreeningResponse.model_validate(sr))
                else:
                    errors.append(f"resume_id={rid}: not found")
            except Exception as exc:
                logger.warning("Bulk screen failed resume_id=%d: %s", rid, exc)
                errors.append(f"resume_id={rid}: {exc}")

        return BulkScreeningResponse(
            job_id=job_id,
            screened=len(results),
            failed=len(errors),
            results=results,
            errors=errors,
        )

    # ------------------------------------------------------------------
    # Ranking
    # ------------------------------------------------------------------

    def get_or_screen_candidate(
        self,
        job_id: int,
        resume_id: int,
        domain_profile: Optional[str] = None,
    ) -> Optional[CandidateRankEntry]:
        """
        Return ranked entry for one candidate on a job.
        Runs semantic screening if no stored result exists (e.g. deep link from Candidates).
        """
        job = self.job_service.get_by_id(job_id)
        resume = self.resume_service.get_by_id(resume_id)
        if not job or not resume:
            return None

        row = self.db.execute(
            select(ScreeningResult).where(
                ScreeningResult.job_id == job_id,
                ScreeningResult.resume_id == resume_id,
            )
        ).scalar_one_or_none()

        if not row:
            row = self.screen_resume(resume_id, job_id, domain_profile)
            if not row:
                return None

        return self._build_rank_entry(row, job, resume, rank=1)

    def _build_rank_entry(
        self,
        row: ScreeningResult,
        job,
        resume: Optional[Resume],
        rank: int = 0,
    ) -> CandidateRankEntry:
        bd = row.skill_breakdown or {}
        components = bd.get("score_components") or {}
        req_total = len(job.required_skills or [])
        direct = bd.get("required_direct_count")
        inferred = bd.get("required_inferred_count")
        if direct is not None and inferred is not None and req_total:
            skill_coverage = min(100.0, (direct + inferred * 0.55) / req_total * 100)
        else:
            matched_req = len(
                [s for s in (row.matched_skills or []) if s in (job.required_skills or [])]
            )
            skill_coverage = (matched_req / req_total * 100) if req_total else 100.0

        exp_score = components.get("experience") if isinstance(components, dict) else None
        domain_score = components.get("domain_alignment") if isinstance(components, dict) else None

        return CandidateRankEntry(
            rank=rank,
            resume_id=row.resume_id,
            candidate_name=resume.candidate_name if resume else None,
            email=resume.email if resume else None,
            match_score=round(row.match_score, 2),
            skill_coverage=round(skill_coverage, 1),
            experience_score=round(
                exp_score if exp_score is not None else bd.get("experience", 0), 1
            ),
            domain_alignment=round(
                domain_score if domain_score is not None else bd.get("domain_alignment", 0),
                1,
            ),
            matched_skills=row.matched_skills or [],
            missing_skills=row.missing_skills or [],
            inferred_strengths=bd.get("inferred_strengths", []),
            recommendations=bd.get("recommendations", []),
            score_breakdown={
                k: round(v, 1)
                for k, v in (components if isinstance(components, dict) else bd).items()
                if isinstance(v, (int, float)) and k != "overall"
            },
            screening_id=row.id,
            screened_at=row.created_at,
            shortlisted=row.match_score >= _SHORTLIST_THRESHOLD,
            ai_summary=row.ai_summary,
        )

    def get_results_for_job(self, job_id: int) -> list[ScreeningResult]:
        query = (
            select(ScreeningResult)
            .where(ScreeningResult.job_id == job_id)
            .order_by(ScreeningResult.match_score.desc())
        )
        return list(self.db.execute(query).scalars().all())

    def get_ranked_candidates(
        self,
        job_id: int,
        min_score: float = 0.0,
        domain_filter: Optional[str] = None,
        limit: int = 100,
    ) -> Optional[JobRankingResponse]:
        """
        Return a recruiter-grade ranked candidate list for a job.

        Each entry unpacks the full MatchReport data from skill_breakdown so
        the frontend can display score breakdowns without extra API calls.
        """
        job = self.job_service.get_by_id(job_id)
        if not job:
            return None

        screening_rows = self.get_results_for_job(job_id)

        # Build a resume_id → Resume cache for name/email display
        resume_ids = [r.resume_id for r in screening_rows]
        resumes: Dict[int, Resume] = {}
        for rid in resume_ids:
            r = self.resume_service.get_by_id(rid)
            if r:
                resumes[rid] = r

        entries: List[CandidateRankEntry] = []
        for row in screening_rows:
            if row.match_score < min_score:
                continue
            resume = resumes.get(row.resume_id)

            # Domain filter: primary family + extracted labels
            if domain_filter and resume:
                profile = build_candidate_profile(resume)
                fam = (profile.primary_domain_family or "general").lower()
                labels = [d.lower() for d in (resume.domains or profile.domains or [])]
                needle = domain_filter.lower().replace(" ", "_")
                if needle not in fam and not any(
                    needle in lbl or lbl in needle for lbl in labels
                ):
                    continue

            entries.append(
                self._build_rank_entry(row, job, resume, rank=0)
            )

        # Sort by score (already sorted from DB but domain filter may have changed order)
        entries.sort(key=lambda e: e.match_score, reverse=True)
        for i, e in enumerate(entries[:limit], start=1):
            e.rank = i

        shortlisted = sum(1 for e in entries if e.shortlisted)
        return JobRankingResponse(
            job_id=job_id,
            job_title=job.title,
            total_candidates=len(entries),
            shortlisted_count=shortlisted,
            shortlist_threshold=_SHORTLIST_THRESHOLD,
            candidates=entries[:limit],
        )
