"""
Recruiter recommendation engine — actionable next steps from gap analysis.

Designed for extension with LLM narratives (gpt-4o-mini) without changing
the structured recommendation list contract.
"""

from __future__ import annotations

from typing import Any, Dict, List

from app.ai_engine.matching.types import CandidateProfile, JobRequirements, MatchReport


class RecommendationEngine:
    """Generate prioritized recruiter recommendations."""

    def build(
        self,
        job: JobRequirements,
        candidate: CandidateProfile,
        report: MatchReport,
    ) -> List[str]:
        recs: List[str] = []

        if report.overall_score >= 85:
            recs.append("Strong match — prioritize for interview")
        elif report.overall_score >= 70:
            recs.append("Good fit — schedule technical screen")
        elif report.overall_score >= 50:
            recs.append("Partial fit — consider with skill development plan")
        else:
            recs.append("Weak match — review gaps before advancing")

        if report.inferred_strengths and len(report.inferred_strengths) >= len(report.matched_skills) // 2:
            recs.append(
                "Score includes ontology-inferred skills — verify direct resume evidence in interview"
            )

        for skill in report.missing_skills[:5]:
            recs.append(
                f"Upskill or document project evidence for: {skill}"
            )

        for cert in report.gap_analysis.get("certification_gaps", [])[:3]:
            recs.append(f"Add {cert} certification to strengthen profile")

        for exp_gap in report.gap_analysis.get("experience_gaps", [])[:2]:
            recs.append(exp_gap)

        if report.inferred_strengths:
            top = ", ".join(report.inferred_strengths[:3])
            recs.append(f"Inferred strengths from ontology: {top}")

        if report.domain_alignment:
            recs.append(
                f"Domain alignment: {', '.join(report.domain_alignment[:4])}"
            )

        domain = job.domain_profile
        if domain != "software" and report.overall_score < 60:
            recs.append(
                f"Consider {domain}-specific portfolio or certifications"
            )

        return recs[:12]

    def enrich_with_llm(
        self,
        report: MatchReport,
        job_title: str,
        *,
        grounded_context_json: str | None = None,
    ) -> str:
        """
        LLM narratives must use grounded_context_json from DB/dataset/matcher.
        Without context, returns deterministic engine text only.
        """
        base = (
            f"Match score {report.overall_score:.0f}/100 for {job_title}. "
            f"{len(report.matched_skills)} required skills matched, "
            f"{len(report.missing_skills)} gaps identified."
        )
        if not grounded_context_json:
            return base
        from app.ai_engine.llm_client import generate_grounded_recruiter_narrative
        from app.ai_engine.grounded_context import ScreeningGroundedContext
        import json

        try:
            data = json.loads(grounded_context_json)
            engine = data.get("matching_engine", {})
            ctx = ScreeningGroundedContext(
                resume_id=data.get("resume_id", 0),
                job_id=data.get("job_id", 0),
                candidate_name=data.get("candidate", {}).get("name", "Candidate"),
                job_title=data.get("role", {}).get("title", job_title),
                company_name=data.get("role", {}).get("company"),
                overall_match_score=engine.get("overall_match_score", report.overall_score),
                matched_skills=engine.get("matched_skills", report.matched_skills),
                missing_skills=engine.get("missing_skills", report.missing_skills),
                required_skills=data.get("role", {}).get("required_skills", []),
                preferred_skills=data.get("role", {}).get("preferred_skills", []),
                recommendations=engine.get("recommendations", report.recommendations),
                score_components=engine.get("score_components_percent", {}),
                inferred_strengths=engine.get("inferred_strengths", []),
                candidate_domains=data.get("candidate", {}).get("domains", []),
                experience_titles=data.get("candidate", {}).get("experience_titles", []),
                project_technologies=data.get("candidate", {}).get("project_technologies", []),
                ontology_skills=data.get("candidate", {}).get("ontology_skills", []),
                dataset_source=data.get("role", {}).get("dataset_source", "unknown"),
                employment_type=data.get("role", {}).get("employment_type"),
                location=data.get("role", {}).get("location"),
            )
            ctx.context_json = grounded_context_json
            narrative = generate_grounded_recruiter_narrative(ctx)
            return narrative or base
        except Exception:
            return base
