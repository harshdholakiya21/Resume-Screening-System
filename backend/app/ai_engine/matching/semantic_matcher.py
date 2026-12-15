"""
Ontology-aware semantic resume ↔ job matcher.

Architecture (embedding-ready):
  1. Resolve skills to canonical MIND names (SkillResolver)
  2. Score overlap + inferred + experience + education (ScoringEngine)
  3. Gap analysis + recommendations (GapAnalyzer, RecommendationEngine)

Future: plug EmbeddingService vectors into skill overlap without API changes.
"""

from __future__ import annotations

import logging
import re
from typing import List, Optional, Set

from app.ai_engine.matching.domain_profiles import get_domain_profile
from app.ai_engine.matching.domain_routing import (
    CandidateDomainContext,
    build_candidate_domain_context,
    evaluate_domain_gate,
    apply_domain_score_adjustment,
    classify_job_role_intelligence,
)
from app.ai_engine.matching.gap_analyzer import GapAnalyzer
from app.ai_engine.matching.match_analytics import (
    employment_type_fit,
    project_skill_overlap,
    role_title_fit,
)
from app.ai_engine.matching.recommendation_engine import RecommendationEngine
from app.ai_engine.matching.scoring_engine import ScoringEngine
from app.ai_engine.matching.skill_resolver import SkillResolver
from app.ai_engine.matching.types import CandidateProfile, JobRequirements, MatchReport
from app.config import get_settings

logger = logging.getLogger(__name__)

YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")


class SemanticMatcher:
    """
    Production-grade ontology-aware matcher.

    Backward compatible: exposes same tuple shape as legacy SkillMatcher
    via `match_legacy()` for screening_service migration.
    """

    def __init__(
        self,
        threshold: Optional[float] = None,
        domain_profile: str = "software",
    ) -> None:
        settings = get_settings()
        self.threshold = threshold if threshold is not None else settings.skill_match_threshold
        self.resolver = SkillResolver()
        self.scoring = ScoringEngine(domain_profile=domain_profile)
        self.gap_analyzer = GapAnalyzer()
        self.recommender = RecommendationEngine()

    def match(
        self,
        candidate: CandidateProfile,
        job: JobRequirements,
    ) -> MatchReport:
        profile_name = job.domain_profile or job.primary_domain or "software"
        self.scoring.profile = get_domain_profile(profile_name)

        domain_ctx = self._candidate_domain_context(candidate)
        job_intel = classify_job_role_intelligence(
            job.title,
            job.required_skills,
        )
        job_intel.primary_domain = job.primary_domain or job_intel.primary_domain
        job_intel.role_family = job.role_family or job_intel.role_family
        job_intel.domain_profile = profile_name

        gate = evaluate_domain_gate(domain_ctx, job_intel, role_title=job.title)

        cand_canonical = self.resolver.canonical_set(candidate.canonical_skills or candidate.all_skills)
        cand_inferred = self.resolver.canonical_set(candidate.inferred_skills)
        cand_all = cand_canonical | cand_inferred

        matched: List[str] = []
        missing: List[str] = []
        inferred_matched: List[str] = []
        inferred_strengths: List[str] = []
        required_direct: List[str] = []
        required_inferred: List[str] = []
        explanations: List[str] = []

        for req in job.required_skills:
            direct, inferred, canonical = self.resolver.match_skill(
                req, cand_canonical, cand_inferred
            )
            if direct:
                matched.append(canonical)
                required_direct.append(canonical)
                explanations.append(f"Required '{req}' matched directly as {canonical}")
            elif inferred:
                inferred_matched.append(canonical)
                inferred_strengths.append(canonical)
                required_inferred.append(canonical)
                matched.append(canonical)
                explanations.append(
                    f"Required '{req}' matched via ontology inference ({canonical}) — partial credit"
                )
            else:
                missing.append(canonical)
                explanations.append(f"Required '{req}' not found (expected {canonical})")

        preferred_matched: List[str] = []
        for pref in job.preferred_skills or []:
            direct, inferred, canonical = self.resolver.match_skill(
                pref, cand_canonical, cand_inferred
            )
            if direct or inferred:
                preferred_matched.append(canonical)

        domain_overlap = [
            d for d in job.domains
            if any(d.lower() in cd.lower() or cd.lower() in d.lower() for cd in candidate.domains)
        ]

        role_fit = role_title_fit(
            job.title,
            experience_titles=candidate.experience_titles,
            headline=candidate.headline,
            summary=candidate.summary,
        )
        project_pool = (
            candidate.project_technologies
            + candidate.experience_technologies
            + list(candidate.all_skills)
        )
        project_score = project_skill_overlap(project_pool, job.required_skills)

        is_fresher = (
            (candidate.experience_years or 0) <= 1.5
            or any(
                k in " ".join(candidate.experience_titles).lower()
                for k in ("intern", "fresher", "graduate", "student", "trainee")
            )
        )
        employment_score = employment_type_fit(
            job.employment_type,
            candidate.experience_years,
            is_fresher,
        )

        if job.min_experience_years and job.min_experience_years > 0:
            exp_score = self.scoring.experience_alignment(
                candidate.experience_years,
                job.min_experience_years,
            )
        else:
            exp_score = round(
                0.45 * role_fit + 0.35 * project_score + 0.20 * employment_score,
                1,
            )

        edu_score = self.scoring.keyword_overlap_score(
            candidate.education_titles,
            job.education_keywords,
        )
        cert_score = self.scoring.keyword_overlap_score(
            candidate.certifications,
            job.certification_keywords,
        )

        overall, breakdown, components = self.scoring.score(
            job,
            candidate,
            required_matched=matched,
            required_missing=missing,
            preferred_matched=preferred_matched,
            inferred_matched=inferred_matched,
            domain_overlap=domain_overlap,
            experience_score=exp_score,
            education_score=edu_score,
            certification_score=cert_score,
            project_score=project_score,
            role_fit_score=role_fit,
            required_matched_direct=required_direct,
            required_matched_inferred=required_inferred,
        )

        domain_pct = components.get("domain_alignment", breakdown.get("domain_alignment", 0))
        overall, routing_extras = apply_domain_score_adjustment(
            overall,
            gate,
            domain_pct if isinstance(domain_pct, (int, float)) else 0,
            domain_ctx,
        )
        components.update(routing_extras)
        breakdown["overall"] = overall

        if gate.hard_reject:
            explanations.insert(
                0,
                f"Domain gate: {gate.reason} — score capped for recruiter review",
            )
        elif gate.penalty_points > 0:
            explanations.append(f"Domain routing: {gate.reason}")

        if exp_score < 60 and job.min_experience_years:
            explanations.append(
                f"Experience below target ({candidate.experience_years or 0:.0f}y vs {job.min_experience_years}y min)"
            )
        if cert_score < 50 and job.certification_keywords:
            explanations.append("Certifications partially aligned with job requirements")
        if domain_overlap:
            explanations.append(f"Domain overlap: {', '.join(domain_overlap[:4])}")
        else:
            explanations.append("Limited domain overlap with job profile")

        if role_fit >= 70:
            explanations.append(f"Strong role-title alignment ({role_fit:.0f}%)")
        if project_score >= 60:
            explanations.append(f"Project/stack overlap with role ({project_score:.0f}%)")
        if len(required_direct) > len(required_inferred):
            explanations.append(
                f"{len(required_direct)} direct skill matches vs {len(required_inferred)} inferred"
            )

        report = MatchReport(
            overall_score=overall,
            domain_routing={
                "gate": gate.to_dict(),
                "job_role_intelligence": job_intel.to_dict(),
                "candidate_domain": domain_ctx.to_dict(),
            },
            matched_skills=sorted(set(matched)),
            missing_skills=sorted(set(missing)),
            preferred_matched=preferred_matched,
            inferred_strengths=sorted(set(inferred_strengths)),
            domain_alignment=domain_overlap,
            score_breakdown=breakdown,
            score_components=components,
            required_direct_count=len(required_direct),
            required_inferred_count=len(required_inferred),
            confidence_explanations=explanations[:20],
            passes_threshold=overall >= self.threshold * 100,
        )

        report.gap_analysis = self.gap_analyzer.analyze(
            job, candidate, report.missing_skills,
            report.inferred_strengths, report.domain_alignment,
        )
        report.recommendations = self.recommender.build(job, candidate, report)

        logger.info(
            "Semantic match: score=%.1f matched=%d missing=%d inferred=%d domain=%s",
            overall,
            len(report.matched_skills),
            len(report.missing_skills),
            len(report.inferred_strengths),
            profile_name,
        )
        return report

    @staticmethod
    def _candidate_domain_context(candidate: CandidateProfile) -> CandidateDomainContext:
        if candidate.domain_context:
            d = candidate.domain_context
            from app.ai_engine.matching.domain_routing import DomainScoreEntry

            scores = [
                DomainScoreEntry(
                    family=x.get("family", "general"),
                    label=x.get("label", ""),
                    confidence=float(x.get("confidence") or 0),
                    source=x.get("source", "combined"),
                )
                for x in d.get("domain_scores") or []
            ]
            return CandidateDomainContext(
                primary_family=d.get("primary_family", "general"),
                primary_label=d.get("primary_label", "General"),
                primary_confidence=float(d.get("primary_confidence") or 0),
                secondary_family=d.get("secondary_family"),
                secondary_confidence=float(d.get("secondary_confidence") or 0),
                domain_scores=scores,
                compatible_families=list(d.get("compatible_families") or []),
                rejected_families=list(d.get("rejected_families") or []),
                specialty_skill_hits=list(d.get("specialty_skill_hits") or []),
                cross_domain_allowed=bool(d.get("cross_domain_allowed")),
            )
        return build_candidate_domain_context(
            extracted_domains=candidate.domains,
            skills=candidate.all_skills,
            experience_titles=candidate.experience_titles,
            summary=candidate.summary,
        )

    def match_legacy(
        self,
        candidate_skills: List[str],
        required_skills: List[str],
        preferred_skills: List[str] | None = None,
    ) -> tuple[float, List[str], List[str], dict[str, float]]:
        """
        Drop-in for legacy SkillMatcher.match() — uses ontology resolution.
        """
        candidate = CandidateProfile(all_skills=candidate_skills, canonical_skills=candidate_skills)
        job = JobRequirements(
            required_skills=required_skills,
            preferred_skills=preferred_skills or [],
        )
        report = self.match(candidate, job)
        breakdown = {
            "required_coverage": report.score_breakdown.get("required_skills", 0),
            "preferred_coverage": report.score_breakdown.get("preferred_skills", 0),
            "overall": report.overall_score,
        }
        return (
            report.overall_score,
            report.matched_skills,
            report.missing_skills,
            breakdown,
        )

    @staticmethod
    def estimate_experience_years(experience_records: List[dict]) -> Optional[float]:
        """Rough years from experience record dicts (duration / years)."""
        years: Set[int] = set()
        for rec in experience_records:
            for field in ("duration", "start_date", "end_date", "raw"):
                val = rec.get(field) if isinstance(rec, dict) else None
                if val:
                    for m in YEAR_RE.finditer(str(val)):
                        years.add(int(m.group(1)))
        if len(years) >= 2:
            return float(max(years) - min(years))
        if len(years) == 1:
            return 1.0
        return None
