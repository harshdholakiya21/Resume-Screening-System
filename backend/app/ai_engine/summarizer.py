from typing import List, Optional

from app.ai_engine.grounded_context import ScreeningGroundedContext, build_screening_context
from app.ai_engine.llm_client import generate_grounded_recruiter_narrative, is_llm_configured
from app.ai_engine.matching.types import MatchReport
from app.models.job import Job
from app.models.resume import Resume


class ScreeningSummarizer:
    """Summaries from DB/dataset/matcher facts — optional OpenAI paraphrase only."""

    def summarize_grounded(self, ctx: ScreeningGroundedContext) -> str:
        """Rule-based summary always available; OpenAI only paraphrases grounded context."""
        base = self._rule_based_from_context(ctx)

        if is_llm_configured():
            narrative = generate_grounded_recruiter_narrative(ctx)
            if narrative:
                return narrative

        return base

    @staticmethod
    def _rule_based_from_context(ctx: ScreeningGroundedContext) -> str:
        matched = ", ".join(ctx.matched_skills[:12]) or "none"
        missing = ", ".join(ctx.missing_skills[:10]) or "none"
        company = f" at {ctx.company_name}" if ctx.company_name else ""
        return (
            f"{ctx.candidate_name} scored {ctx.overall_match_score:.1f}% for "
            f"'{ctx.job_title}'{company} (source: {ctx.dataset_source}). "
            f"Engine-matched skills: {matched}. Gaps vs role requirements: {missing}."
        )

    def summarize_from_screening(
        self,
        resume: Resume,
        job: Job,
        report: MatchReport,
    ) -> str:
        """Preferred path: full grounded context from ORM + match report."""
        ctx = build_screening_context(
            resume,
            job,
            match_score=report.overall_score,
            matched_skills=list(report.matched_skills),
            missing_skills=list(report.missing_skills),
            report=report,
        )
        return self.summarize_grounded(ctx)

    def summarize(
        self,
        candidate_name: Optional[str],
        match_score: float,
        matched_skills: List[str],
        missing_skills: List[str],
        job_title: str,
        *,
        recommendations: Optional[List[str]] = None,
        score_components: Optional[dict] = None,
        resume: Optional[Resume] = None,
        job: Optional[Job] = None,
        report: Optional[MatchReport] = None,
    ) -> str:
        """Backward-compatible; uses full grounding when resume+job+report provided."""
        if resume and job and report:
            return self.summarize_from_screening(resume, job, report)

        if resume and job:
            ctx = build_screening_context(
                resume,
                job,
                match_score=match_score,
                matched_skills=matched_skills,
                missing_skills=missing_skills,
                recommendations=recommendations,
                score_components=score_components,
            )
            return self.summarize_grounded(ctx)

        ctx = ScreeningGroundedContext(
            resume_id=resume.id if resume else 0,
            job_id=job.id if job else 0,
            candidate_name=candidate_name or "The candidate",
            job_title=job_title,
            company_name=None,
            overall_match_score=match_score,
            matched_skills=matched_skills,
            missing_skills=missing_skills,
            required_skills=list(job.required_skills or []) if job else [],
            preferred_skills=list(job.preferred_skills or []) if job else [],
            recommendations=recommendations or [],
            score_components=score_components or {},
            inferred_strengths=[],
            candidate_domains=list(resume.domains or []) if resume else [],
            experience_titles=[],
            project_technologies=[],
            ontology_skills=list(resume.extracted_skills or []) if resume else matched_skills,
            dataset_source="partial_context",
            employment_type=None,
            location=None,
        )
        ctx.context_json = ctx.to_prompt_block()
        return self.summarize_grounded(ctx)

    async def summarize_with_llm(self, context: str) -> str:
        """Legacy — context must already be grounded text from our pipeline."""
        return context
