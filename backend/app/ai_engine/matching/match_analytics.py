"""
Supplementary match analytics — role fit, project overlap, employment alignment.

Uses extraction fields that the core skill overlap path ignores.
"""

from __future__ import annotations

import re
from typing import Iterable, List, Optional, Set

_ROLE_STOP = frozenset(
    {
        "a", "an", "the", "and", "or", "for", "at", "in", "of", "to", "with",
        "intern", "internship", "trainee", "developer", "engineer", "role",
        "position", "job", "full", "time", "stack", "software", "web", "junior",
        "senior", "associate", "based", "training", "and",
    }
)

_TOKEN_RE = re.compile(r"[a-z0-9+#.]+", re.I)


def _tokens(text: str) -> Set[str]:
    if not text:
        return set()
    return {
        t.lower()
        for t in _TOKEN_RE.findall(text)
        if len(t) > 2 and t.lower() not in _ROLE_STOP
    }


def role_title_fit(
    job_title: str,
    *,
    experience_titles: List[str],
    headline: Optional[str] = None,
    summary: Optional[str] = None,
) -> float:
    """0–100 overlap between job title tokens and candidate career signals."""
    job_tokens = _tokens(job_title)
    if not job_tokens:
        return 50.0

    candidate_text = " ".join(experience_titles)
    if headline:
        candidate_text += f" {headline}"
    if summary:
        candidate_text += f" {summary[:400]}"
    cand_tokens = _tokens(candidate_text)
    if not cand_tokens:
        return 35.0

    overlap = len(job_tokens & cand_tokens)
    ratio = overlap / len(job_tokens)
    # Title-specific tech words (node, react, backend) weigh more
    return min(100.0, 25.0 + ratio * 75.0)


def project_skill_overlap(
    candidate_tech: Iterable[str],
    job_required: Iterable[str],
) -> float:
    """0–100 — projects + stack vs role required skills (case-insensitive)."""
    job_set = {str(s).strip().lower() for s in job_required if s and str(s).strip()}
    if not job_set:
        return 50.0

    cand_set: Set[str] = set()
    for item in candidate_tech:
        raw = str(item).strip().lower()
        if not raw:
            continue
        cand_set.add(raw)
        for part in re.split(r"[,;/|]", raw):
            p = part.strip()
            if len(p) > 1:
                cand_set.add(p)

    if not cand_set:
        return 30.0

    hits = 0
    for req in job_set:
        if req in cand_set:
            hits += 1
            continue
        if any(req in c or c in req for c in cand_set):
            hits += 1

    return min(100.0, hits / len(job_set) * 100.0)


def employment_type_fit(
    job_employment_type: Optional[str],
    candidate_years: Optional[float],
    is_fresher_signals: bool,
) -> float:
    """Align intern/fresher roles with junior candidates."""
    if not job_employment_type:
        return 50.0

    et = job_employment_type.lower()
    years = candidate_years or 0.0

    if et == "intern":
        if years <= 2.0 or is_fresher_signals:
            return 92.0
        if years <= 4.0:
            return 65.0
        return 40.0

    if et == "full_time_fresher":
        if years <= 1.5 or is_fresher_signals:
            return 88.0
        if years <= 3.0:
            return 70.0
        return 55.0

    if et == "professional":
        if years >= 3.0:
            return 90.0
        if years >= 1.5:
            return 72.0
        return 45.0

    return 55.0


def match_tier(score: float) -> str:
    if score >= 82:
        return "strong"
    if score >= 68:
        return "good"
    if score >= 52:
        return "moderate"
    return "weak"


def raw_score_components(
    *,
    required_pct: float,
    preferred_pct: float,
    inferred_pct: float,
    experience_pct: float,
    education_pct: float,
    certification_pct: float,
    domain_pct: float,
    project_pct: float,
    role_fit_pct: float,
) -> dict[str, float]:
    """Unweighted 0–100 dimensions for recruiter-facing charts."""
    return {
        "required_skills": round(required_pct, 1),
        "preferred_skills": round(preferred_pct, 1),
        "inferred_capabilities": round(inferred_pct, 1),
        "experience": round(experience_pct, 1),
        "education": round(education_pct, 1),
        "certifications": round(certification_pct, 1),
        "domain_alignment": round(domain_pct, 1),
        "project_alignment": round(project_pct, 1),
        "role_fit": round(role_fit_pct, 1),
    }
