"""
OpenAI helper — dataset- and database-grounded narratives only.

The model paraphrases facts from PostgreSQL + hiring dataset + matching engine.
It must not invent skills, companies, or scores.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from app.ai_engine.grounded_context import (
    GROUNDED_SYSTEM_PROMPT,
    ScreeningGroundedContext,
)
from app.config import get_settings

logger = logging.getLogger(__name__)

# Obvious hallucination patterns (skills mentioned but not in allowlist)
_SKILL_LIKE = re.compile(r"\b([A-Z][a-zA-Z+#.]{2,}(?:\s+[A-Z][a-zA-Z+#.]{2,})*)\b")


def is_llm_configured() -> bool:
    key = (get_settings().openai_api_key or "").strip()
    return bool(key and not key.startswith("sk-your"))


def _validate_grounded_output(text: str, ctx: ScreeningGroundedContext) -> bool:
    """
    Reject narratives that cite scores inconsistent with engine output
    or mention too many unknown proper-noun skills.
    """
    if not text or len(text) < 20:
        return False

    score_str = f"{ctx.overall_match_score:.0f}"
    score_str_1 = f"{ctx.overall_match_score:.1f}"
    if score_str not in text and score_str_1 not in text:
        # Allow rounded mention like "63%" when score is 63.2
        rounded = str(int(round(ctx.overall_match_score)))
        if f"{rounded}%" not in text and rounded not in text:
            logger.info("Grounded LLM output omitted engine score — rejecting")
            return False

    unknown_hits = 0
    for m in _SKILL_LIKE.findall(text):
        token = m.strip().lower()
        if len(token) < 3:
            continue
        if token in {"the", "this", "candidate", "role", "company", "match", "skills"}:
            continue
        if any(token in a or a in token for a in ctx.allowed_terms):
            continue
        if token in (ctx.candidate_name or "").lower():
            continue
        if token in (ctx.company_name or "").lower():
            continue
        unknown_hits += 1
        if unknown_hits >= 3:
            logger.info("Grounded LLM cited terms outside allowlist — rejecting")
            return False

    return True


def generate_grounded_recruiter_narrative(
    ctx: ScreeningGroundedContext,
) -> Optional[str]:
    """
    Produce a recruiter summary using ONLY grounded context from DB/dataset/matcher.
    Returns None if OpenAI unavailable or output fails validation.
    """
    if not is_llm_configured():
        return None

    settings = get_settings()
    if not settings.llm_grounded_only:
        logger.warning("llm_grounded_only=false is deprecated; using grounded mode anyway")

    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key)

        user_prompt = (
            "GROUNDED_CONTEXT (from database and matching engine — do not add external facts):\n"
            f"{ctx.to_prompt_block()}\n\n"
            "Write the recruiter screening note using ONLY the JSON above."
        )

        response = client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": GROUNDED_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=300,
            temperature=0.2,
        )
        text = (response.choices[0].message.content or "").strip()
        if text and _validate_grounded_output(text, ctx):
            return text
        if text:
            logger.warning("Grounded LLM output failed validation; using rule-based summary")
        return None
    except Exception as exc:
        logger.warning("OpenAI grounded narrative failed: %s", exc)
        return None


def generate_recruiter_narrative(
    *,
    job_title: str,
    candidate_name: str,
    match_score: float,
    matched_skills: list[str],
    missing_skills: list[str],
    recommendations: list[str],
    score_components: Optional[dict] = None,
) -> Optional[str]:
    """
    Legacy entry — builds minimal context without full resume/job rows.
    Prefer generate_grounded_recruiter_narrative(ScreeningGroundedContext).
    """
    from app.ai_engine.grounded_context import ScreeningGroundedContext

    minimal = ScreeningGroundedContext(
        resume_id=0,
        job_id=0,
        candidate_name=candidate_name,
        job_title=job_title,
        company_name=None,
        overall_match_score=match_score,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        required_skills=[],
        preferred_skills=[],
        recommendations=recommendations,
        score_components=score_components or {},
        inferred_strengths=[],
        candidate_domains=[],
        experience_titles=[],
        project_technologies=[],
        ontology_skills=matched_skills,
        dataset_source="legacy_minimal_context",
        employment_type=None,
        location=None,
        allowed_terms={s.lower() for s in matched_skills + missing_skills if s},
    )
    minimal.context_json = minimal.to_prompt_block()
    return generate_grounded_recruiter_narrative(minimal)
