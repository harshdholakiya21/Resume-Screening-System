"""
Data intelligence — skill frequencies, domain distributions, ontology analytics.

Analytics-ready aggregates for recruiter dashboards and future BI pipelines.
"""

from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.resume import Resume
from app.models.resume_entities import ResumeDomain, ResumeSkill
from app.models.screening import ScreeningResult


class IntelligenceAnalyticsService:
    """Compute platform-wide intelligence metrics from PostgreSQL."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def skill_frequencies(self, limit: int = 50) -> List[Dict[str, Any]]:
        rows = self.db.execute(
            select(
                ResumeSkill.canonical_name,
                ResumeSkill.skill_name,
                func.count().label("cnt"),
            )
            .where(ResumeSkill.canonical_name.isnot(None))
            .group_by(ResumeSkill.canonical_name, ResumeSkill.skill_name)
            .order_by(func.count().desc())
            .limit(limit)
        ).all()
        return [
            {
                "canonical_name": r[0] or r[1],
                "skill_name": r[1],
                "count": r[2],
            }
            for r in rows
        ]

    def domain_distributions(self, limit: int = 30) -> List[Dict[str, Any]]:
        rows = self.db.execute(
            select(ResumeDomain.domain_name, func.count())
            .group_by(ResumeDomain.domain_name)
            .order_by(func.count().desc())
            .limit(limit)
        ).all()
        return [{"domain": r[0], "count": r[1]} for r in rows]

    def top_inferred_skills(self, limit: int = 30) -> List[Dict[str, Any]]:
        rows = self.db.execute(
            select(ResumeSkill.canonical_name, func.count())
            .where(ResumeSkill.inferred.is_(True))
            .group_by(ResumeSkill.canonical_name)
            .order_by(func.count().desc())
            .limit(limit)
        ).all()
        return [{"skill": r[0], "count": r[1]} for r in rows]

    def ontology_usage_stats(self) -> Dict[str, Any]:
        total = self.db.scalar(select(func.count()).select_from(ResumeSkill)) or 0
        with_canonical = self.db.scalar(
            select(func.count())
            .select_from(ResumeSkill)
            .where(ResumeSkill.canonical_name.isnot(None))
        ) or 0
        inferred = self.db.scalar(
            select(func.count())
            .select_from(ResumeSkill)
            .where(ResumeSkill.inferred.is_(True))
        ) or 0
        return {
            "total_skill_records": total,
            "canonical_mapped": with_canonical,
            "inferred_skills": inferred,
            "canonical_coverage_pct": round(with_canonical / total * 100, 2) if total else 0,
        }

    def recruiter_scoring_metrics(self, job_id: Optional[int] = None) -> Dict[str, Any]:
        q = select(
            func.avg(ScreeningResult.match_score),
            func.max(ScreeningResult.match_score),
            func.min(ScreeningResult.match_score),
            func.count(),
        )
        if job_id:
            q = q.where(ScreeningResult.job_id == job_id)
        row = self.db.execute(q).one()
        return {
            "job_id": job_id,
            "avg_match_score": round(float(row[0] or 0), 2),
            "max_match_score": round(float(row[1] or 0), 2),
            "min_match_score": round(float(row[2] or 0), 2),
            "screening_count": row[3] or 0,
        }

    def dashboard_snapshot(self) -> Dict[str, Any]:
        resume_count = self.db.scalar(select(func.count()).select_from(Resume)) or 0
        scoring = self.recruiter_scoring_metrics()
        return {
            "resume_count": resume_count,
            "skill_frequencies": self.skill_frequencies(20),
            "domain_distributions": self.domain_distributions(15),
            "top_inferred_skills": self.top_inferred_skills(15),
            "ontology_usage": self.ontology_usage_stats(),
            "recruiter_scoring": scoring,
            "scoring_metrics": scoring,
        }

    def ontology_analytics_from_details(self, limit: int = 100) -> Dict[str, int]:
        """
        Scan recent extracted_details JSONB for ontology rejection patterns.
        Useful before resume_skills table is fully populated.
        """
        counter: Counter[str] = Counter()
        resumes = self.db.scalars(select(Resume).limit(limit)).all()
        for r in resumes:
            ont = (r.extracted_details or {}).get("ontology_intelligence") or {}
            for token in ont.get("rejected_tokens", []) or []:
                counter[str(token)] += 1
        return dict(counter.most_common(25))
