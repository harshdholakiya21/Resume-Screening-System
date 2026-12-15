"""
Grounded OpenAI assist for resume extraction.

The model may ONLY structure text that already appears in the resume — never invent
companies, roles, skills, or education. Used to recover missed entries (e.g. second job).
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

from app.ai_engine.llm_client import is_llm_configured
from app.ai_engine.resume_intelligence.models import (
    EducationRecord,
    ExperienceRecord,
    ResumeIntelligenceResult,
)
from app.config import get_settings

logger = logging.getLogger(__name__)

EXTRACTION_SYSTEM_PROMPT = """You are a resume structuring assistant for CandidateAI.

CRITICAL RULES:
1. You receive VERBATIM resume text and optional rule-based extraction from our parsers.
2. You may ONLY output facts that appear in the resume text — do NOT invent employers, roles, skills, dates, or schools.
3. If the rule-based JSON missed a second job or degree that is clearly in the text, add it.
4. If unsure, omit the field — never guess.
5. Return valid JSON only, matching the schema in the user message.
6. Do not use general knowledge about companies or technologies not written in the resume."""


def _normalize_whitespace(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


def _appears_in_source(value: Optional[str], source: str) -> bool:
    if not value or not value.strip():
        return True
    v = _normalize_whitespace(value)
    src = _normalize_whitespace(source)
    if len(v) < 3:
        return v in src
    return v in src


def _dict_to_experience(items: List[dict], source: str) -> List[ExperienceRecord]:
    out: List[ExperienceRecord] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        role = item.get("role") or item.get("title")
        company = item.get("company_name") or item.get("company")
        if role and not _appears_in_source(str(role), source):
            continue
        if company and not _appears_in_source(str(company), source):
            continue
        resp = item.get("responsibilities") or []
        if isinstance(resp, str):
            resp = [resp]
        out.append(
            ExperienceRecord(
                company_name=str(company)[:255] if company else None,
                role=str(role)[:255] if role else None,
                duration=str(item.get("duration"))[:120] if item.get("duration") else None,
                responsibilities=[
                    str(r)[:500] for r in resp if r and _appears_in_source(str(r), source)
                ][:12],
                technologies=[
                    str(t) for t in (item.get("technologies") or []) if _appears_in_source(str(t), source)
                ][:20],
                confidence=0.75,
            )
        )
    return out


def _dict_to_education(items: List[dict], source: str) -> List[EducationRecord]:
    out: List[EducationRecord] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        degree = item.get("degree")
        if degree and not _appears_in_source(str(degree), source):
            continue
        inst = item.get("university") or item.get("college") or item.get("institution")
        if inst and not _appears_in_source(str(inst), source):
            continue
        out.append(
            EducationRecord(
                degree=str(degree)[:255] if degree else None,
                specialization=str(item.get("specialization"))[:255]
                if item.get("specialization")
                else None,
                college=str(item.get("college"))[:255] if item.get("college") else None,
                university=str(item.get("university"))[:255] if item.get("university") else None,
                cgpa=str(item.get("cgpa")) if item.get("cgpa") else None,
                graduation_year=str(item.get("graduation_year") or item.get("year"))
                if item.get("graduation_year") or item.get("year")
                else None,
                confidence=0.75,
            )
        )
    return out


def _call_extraction_llm(resume_text: str, rule_snapshot: dict) -> Optional[dict]:
    if not is_llm_configured():
        return None
    settings = get_settings()
    if not getattr(settings, "llm_extraction_enabled", True):
        return None

    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key)
        user = (
            "Resume text (verbatim — only source of truth):\n"
            f"---\n{resume_text[:14000]}\n---\n\n"
            "Rule-based extraction from our engine (may be incomplete):\n"
            f"{json.dumps(rule_snapshot, indent=2)[:8000]}\n\n"
            "Return JSON:\n"
            "{\n"
            '  "experience": [{"role":"","company_name":"","duration":"","responsibilities":[],"technologies":[]}],\n'
            '  "education": [{"degree":"","college":"","university":"","cgpa":"","graduation_year":""}],\n'
            '  "projects": [{"project_name":"","description":"","technologies":[]}]\n'
            "}\n"
            "Include ALL jobs and degrees visible in the resume text. Do not invent data."
        )
        response = client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                {"role": "user", "content": user},
            ],
            max_tokens=2000,
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        raw = (response.choices[0].message.content or "").strip()
        return json.loads(raw)
    except Exception as exc:
        logger.warning("Grounded extraction LLM failed: %s", exc)
        return None


def _merge_experience(
    rule_based: List[ExperienceRecord],
    llm_based: List[ExperienceRecord],
) -> List[ExperienceRecord]:
    """Prefer more complete list; dedupe by company+role+duration."""
    seen = set()
    merged: List[ExperienceRecord] = []

    for exp in llm_based if len(llm_based) > len(rule_based) else rule_based:
        key = (
            (exp.company_name or "").lower(),
            (exp.role or "").lower(),
            (exp.duration or "").lower(),
        )
        if key in seen and key != ("", "", ""):
            continue
        seen.add(key)
        merged.append(exp)

    if len(rule_based) > len(merged):
        for exp in rule_based:
            key = (
                (exp.company_name or "").lower(),
                (exp.role or "").lower(),
                (exp.duration or "").lower(),
            )
            if key not in seen:
                seen.add(key)
                merged.append(exp)

    return merged[:20]


def enrich_extraction_with_llm(
    result: ResumeIntelligenceResult,
    resume_text: str,
) -> ResumeIntelligenceResult:
    """
    Optionally augment rule-based extraction when entries are missing vs section markers.
    """
    if not resume_text or not is_llm_configured():
        return result

    from app.ai_engine.resume_intelligence.patterns import DATE_RANGE_RE

    exp_section = ""
    if result.ontology_intelligence:
        ds = result.ontology_intelligence.get("document_structure") or {}
        for seg in ds.get("segments") or []:
            if seg.get("key") == "experience":
                exp_section = seg.get("text") or ""
                break

    date_count = len(DATE_RANGE_RE.findall(exp_section or resume_text))
    needs_help = len(result.experience) < max(2, date_count) or len(result.education) < 1

    if not needs_help and len(result.experience) >= 1:
        return result

    snapshot = {
        "experience": [
            {
                "role": e.role,
                "company_name": e.company_name,
                "duration": e.duration,
                "responsibilities": e.responsibilities[:5],
            }
            for e in result.experience
        ],
        "education": [
            {
                "degree": e.degree,
                "college": e.college,
                "university": e.university,
                "graduation_year": e.graduation_year,
            }
            for e in result.education
        ],
        "skills_sample": result.skills.flat_list()[:30],
    }

    llm_data = _call_extraction_llm(resume_text, snapshot)
    if not llm_data:
        return result

    source = resume_text
    llm_exp = _dict_to_experience(llm_data.get("experience") or [], source)
    if llm_exp:
        result.experience = _merge_experience(result.experience, llm_exp)
        logger.info(
            "LLM grounded extraction: experience %d -> %d",
            len(snapshot["experience"]),
            len(result.experience),
        )

    llm_edu = _dict_to_education(llm_data.get("education") or [], source)
    if llm_edu and len(llm_edu) > len(result.education):
        result.education = llm_edu[:10]

    meta = result.extraction_meta
    if meta:
        meta.engine_version = f"{meta.engine_version}+llm-grounded"

    return result
