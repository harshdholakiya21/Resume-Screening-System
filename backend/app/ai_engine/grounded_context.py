"""
Grounded context for LLM calls — all facts sourced from DB + datasets.

OpenAI must NOT invent skills, companies, scores, or requirements.
Only paraphrase data produced by extraction, ETL job_roles, and semantic matching.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, TYPE_CHECKING

from app.ai_engine.matching.types import MatchReport

if TYPE_CHECKING:
    from app.models.job import Job
    from app.models.resume import Resume


@dataclass
class ScreeningGroundedContext:
    """Structured facts passed to the LLM (and used for post-validation)."""

    resume_id: int
    job_id: int
    candidate_name: str
    job_title: str
    company_name: Optional[str]
    overall_match_score: float
    matched_skills: List[str]
    missing_skills: List[str]
    required_skills: List[str]
    preferred_skills: List[str]
    recommendations: List[str]
    score_components: Dict[str, float]
    inferred_strengths: List[str]
    candidate_domains: List[str]
    experience_titles: List[str]
    project_technologies: List[str]
    ontology_skills: List[str]
    dataset_source: str
    employment_type: Optional[str]
    location: Optional[str]
    allowed_terms: Set[str] = field(default_factory=set)
    context_json: str = ""

    def to_prompt_block(self) -> str:
        return self.context_json or json.dumps(
            {
                "source": "CandidateAI PostgreSQL + hiring dataset (companies/job_roles ETL)",
                "resume_id": self.resume_id,
                "job_id": self.job_id,
                "candidate": {
                    "name": self.candidate_name,
                    "domains": self.candidate_domains,
                    "experience_titles": self.experience_titles[:8],
                    "project_technologies": self.project_technologies[:15],
                    "ontology_skills": self.ontology_skills[:25],
                },
                "role": {
                    "title": self.job_title,
                    "company": self.company_name,
                    "employment_type": self.employment_type,
                    "location": self.location,
                    "required_skills": self.required_skills,
                    "preferred_skills": self.preferred_skills,
                    "dataset_source": self.dataset_source,
                },
                "matching_engine": {
                    "overall_match_score": round(self.overall_match_score, 2),
                    "matched_skills": self.matched_skills,
                    "missing_skills": self.missing_skills,
                    "inferred_strengths": self.inferred_strengths,
                    "score_components_percent": self.score_components,
                    "recommendations": self.recommendations,
                },
            },
            indent=2,
        )


def _collect_resume_facts(resume: Any) -> tuple[List[str], List[str], List[str], List[str]]:
    details = resume.extracted_details or {}
    ont = details.get("ontology_intelligence") or {}

    ontology_skills: List[str] = []
    for m in ont.get("direct_matches", []) or []:
        if m.get("canonical_name"):
            ontology_skills.append(str(m["canonical_name"]))
    for m in ont.get("inferred_matches", []) or []:
        if m.get("canonical_name"):
            ontology_skills.append(str(m["canonical_name"]))

    if not ontology_skills:
        ontology_skills = list(resume.extracted_skills or details.get("skills_flat") or [])

    domains = list(resume.domains or details.get("domains") or [])

    exp_titles: List[str] = []
    for exp in details.get("experience", []) or []:
        for key in ("role", "title", "position", "company_name"):
            if exp.get(key):
                exp_titles.append(str(exp[key]))

    project_tech: List[str] = []
    for proj in details.get("projects", []) or []:
        project_tech.extend(proj.get("technologies") or [])

    return ontology_skills, domains, exp_titles, project_tech


def _job_dataset_meta(job: Any) -> tuple[Optional[str], str, Optional[str], Optional[str]]:
    tpl = (job.jd_parsed or {}).get("screening_template") or {}
    company = tpl.get("company_name")
    source = "custom_job"
    if tpl.get("job_role_id"):
        source = (
            f"hiring_dataset job_role_id={tpl.get('job_role_id')} "
            f"sheet={tpl.get('source_sheet', 'unknown')}"
        )
    return (
        company,
        source,
        tpl.get("employment_type"),
        tpl.get("location"),
    )


def build_screening_context(
    resume: Any,
    job: Any,
    *,
    match_score: Optional[float] = None,
    matched_skills: Optional[List[str]] = None,
    missing_skills: Optional[List[str]] = None,
    recommendations: Optional[List[str]] = None,
    score_components: Optional[Dict[str, float]] = None,
    inferred_strengths: Optional[List[str]] = None,
    report: Optional[MatchReport] = None,
) -> ScreeningGroundedContext:
    """
    Assemble grounded facts from resume row, job row, and semantic match output.
    """
    if report:
        match_score = report.overall_score
        matched_skills = list(report.matched_skills)
        missing_skills = list(report.missing_skills)
        recommendations = list(report.recommendations)
        score_components = dict(report.score_components or {})
        inferred_strengths = list(report.inferred_strengths)
    elif match_score is None or matched_skills is None or missing_skills is None:
        raise TypeError(
            "build_screening_context requires match_score, matched_skills, and "
            "missing_skills when report is not provided"
        )

    ontology_skills, domains, exp_titles, project_tech = _collect_resume_facts(resume)
    company, dataset_source, employment_type, location = _job_dataset_meta(job)

    required = list(job.required_skills or [])
    preferred = list(job.preferred_skills or [])

    allowed: Set[str] = set()
    for item in (
        matched_skills
        + missing_skills
        + required
        + preferred
        + ontology_skills
        + exp_titles
        + project_tech
        + [job.title, company or "", resume.candidate_name or ""]
    ):
        if item and str(item).strip():
            allowed.add(str(item).strip().lower())

    ctx = ScreeningGroundedContext(
        resume_id=resume.id,
        job_id=job.id,
        candidate_name=resume.candidate_name or f"Resume #{resume.id}",
        job_title=job.title,
        company_name=company,
        overall_match_score=match_score,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        required_skills=required,
        preferred_skills=preferred,
        recommendations=recommendations or [],
        score_components=score_components or {},
        inferred_strengths=inferred_strengths or [],
        candidate_domains=domains,
        experience_titles=exp_titles,
        project_technologies=project_tech,
        ontology_skills=ontology_skills,
        dataset_source=dataset_source,
        employment_type=employment_type,
        location=location,
        allowed_terms=allowed,
    )
    ctx.context_json = ctx.to_prompt_block()
    return ctx


GROUNDED_SYSTEM_PROMPT = """You are a reporting assistant for CandidateAI, an AI resume screening platform.

CRITICAL RULES — you must follow exactly:
1. Use ONLY facts inside the GROUNDED_CONTEXT JSON block. That data comes from:
   - PostgreSQL resume extraction + MIND ontology normalization
   - Job requirements from the hiring dataset (companies + job_roles tables) or recruiter-configured jobs
   - The semantic matching engine (scores, matched/missing skills) — NOT your own assessment
2. Do NOT invent companies, job titles, skills, certifications, scores, or years of experience.
3. Do NOT add skills or requirements that are not listed in the context.
4. The overall_match_score in your narrative must match matching_engine.overall_match_score exactly.
5. If information is missing from context, write "not available in system data" — do not guess.
6. Write 2–4 concise sentences for a recruiter: verdict, evidence from matched skills, main gaps, next step.
7. No bullet lists. No markdown. Plain professional prose only."""
