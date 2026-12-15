"""
Data transformation — Stage 2 of ETL pipeline.

RawJobRow → NormalizedJobRecord

Responsibilities:
- Whitespace cleanup
- Skill parsing & normalization (lowercase, dedupe)
- URL validation for job links
- Duplicate detection hash
- Date parsing
"""

import hashlib
import re
from datetime import date, datetime
from typing import Optional
from urllib.parse import urlparse

import pandas as pd

from app.etl.types import NormalizedJobRecord, RawJobRow

# Skill delimiters common in hiring spreadsheets
SKILL_SPLIT_PATTERN = re.compile(r"[,;|\n/]+|\band\b", re.IGNORECASE)

# Noise phrases stripped before tokenizing skills
SKILL_NOISE_PHRASES = (
    "strong understanding of",
    "proficiency in",
    "knowledge of",
    "experience with",
    "familiarity with",
    "basic fundamentals of",
    "one of the coding language",
    "such as",
)

INVALID_LINK_PLACEHOLDERS = frozenset({"link", "n/a", "na", "-", "tbd", "none", ""})


def clean_whitespace(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    text = re.sub(r"\s+", " ", value.strip())
    return text or None


def normalize_company_name(name: str) -> str:
    cleaned = clean_whitespace(name) or name
    return cleaned.strip()


def normalize_skill_token(token: str) -> Optional[str]:
    """Lowercase, trim, remove trailing punctuation; drop empty/short tokens."""
    token = clean_whitespace(token)
    if not token:
        return None
    lower = token.lower()
    for phrase in SKILL_NOISE_PHRASES:
        lower = lower.replace(phrase, " ")
    lower = re.sub(r"\s+", " ", lower).strip(" .-")
    lower = re.sub(r"\.js$", ".js", lower)  # preserve react.js style
    if len(lower) < 2 or lower in {"cs", "it"}:
        return None
    return lower


def parse_skills(skills_raw: Optional[str]) -> list[str]:
    """
    Parse inconsistent skill strings into a deduplicated normalized list.

    Handles: comma lists, newlines, semicolons, 'and' separators, mixed case.
    """
    if not skills_raw:
        return []

    parts = SKILL_SPLIT_PATTERN.split(skills_raw)
    seen: set[str] = set()
    result: list[str] = []

    for part in parts:
        skill = normalize_skill_token(part)
        if skill and skill not in seen:
            seen.add(skill)
            result.append(skill)

    return result


def normalize_job_link(link: Optional[str]) -> Optional[str]:
    """Reject placeholder 'Link' values; require http(s) URL."""
    cleaned = clean_whitespace(link)
    if not cleaned:
        return None
    if cleaned.lower() in INVALID_LINK_PLACEHOLDERS:
        return None

    if not cleaned.lower().startswith(("http://", "https://")):
        if cleaned.lower().startswith("www."):
            cleaned = f"https://{cleaned}"
        else:
            return None

    parsed = urlparse(cleaned)
    if not parsed.netloc:
        return None
    return cleaned


def parse_posted_date(raw) -> Optional[date]:
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    try:
        parsed = pd.to_datetime(raw, dayfirst=True, errors="coerce")
        if pd.isna(parsed):
            return None
        return parsed.date()
    except (ValueError, TypeError):
        return None


def build_dedupe_hash(
    company: str,
    title: str,
    location: Optional[str],
    job_link: Optional[str],
) -> str:
    """Stable hash for duplicate row detection across sheets and runs."""
    payload = "|".join(
        [
            company.lower().strip(),
            title.lower().strip(),
            (location or "").lower().strip(),
            (job_link or "").lower().strip(),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def transform_row(raw: RawJobRow) -> Optional[NormalizedJobRecord]:
    """
    Transform a single raw row. Returns None if row is empty/header junk.
    """
    company = clean_whitespace(raw.company_name)
    title = clean_whitespace(raw.job_role)

    if not company or not title:
        return None

    company = normalize_company_name(company)
    title = clean_whitespace(title) or title
    location = clean_whitespace(raw.location)
    experience = clean_whitespace(raw.experience)
    skills = parse_skills(raw.skills_raw)
    job_link = normalize_job_link(raw.job_link)
    posted = parse_posted_date(raw.posted_date_raw)

    dedupe = build_dedupe_hash(company, title, location, job_link)

    return NormalizedJobRecord(
        company_name=company,
        job_role=title,
        employment_type=raw.employment_type,
        source_sheet=raw.source_sheet,
        row_index=raw.row_index,
        location=location,
        experience=experience,
        required_skills=skills,
        job_link=job_link,
        posted_date=posted,
        status=clean_whitespace(raw.status),
        dedupe_hash=dedupe,
        raw_metadata={
            "skills_raw": raw.skills_raw,
            "posted_date_raw": str(raw.posted_date_raw) if raw.posted_date_raw else None,
        },
    )
