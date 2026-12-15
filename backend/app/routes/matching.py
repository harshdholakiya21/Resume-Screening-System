from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.matching import GapAnalysisRequest, SemanticMatchRequest, SemanticMatchResponse
from app.services.matching_service import MatchingService

router = APIRouter()


def get_matching_service(db: Session = Depends(get_db)) -> MatchingService:
    return MatchingService(db)


@router.post("/semantic", response_model=SemanticMatchResponse)
def semantic_match(
    payload: SemanticMatchRequest,
    service: MatchingService = Depends(get_matching_service),
):
    """
    Ontology-aware resume ↔ job match with recruiter-grade report.

    Does not persist to screening_results — use POST /screening/run for stored results.
    """
    report = service.match_resume_to_job(
        payload.resume_id,
        payload.job_id,
        domain_profile=payload.domain_profile,
    )
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume or job not found",
        )
    return SemanticMatchResponse(**report.to_dict())


@router.post("/gap-analysis", response_model=SemanticMatchResponse)
def gap_analysis(
    payload: GapAnalysisRequest,
    service: MatchingService = Depends(get_matching_service),
):
    """Skill-gap analysis with recommendations (same report shape as semantic match)."""
    report = service.match_resume_to_job(
        payload.resume_id,
        payload.job_id,
        domain_profile=payload.domain_profile,
    )
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume or job not found",
        )
    return SemanticMatchResponse(**report.to_dict())
