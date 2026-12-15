"""
Section-aware parsing — splits resume into logical blocks.

Uses regex header detection (primary) with optional spaCy hints for validation.
"""

from __future__ import annotations

import re
from typing import Dict, List

from app.ai_engine.resume_intelligence.patterns import (
    BULLET_RE,
    DATE_RANGE_RE,
    ROLE_KEYWORDS,
    SECTION_PATTERNS,
    YEAR_RE,
)


def lines_from_text(text: str) -> List[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def is_section_header(line: str) -> str | None:
    """Return section key if line is a header, else None."""
    clean = line.strip().rstrip(":").strip()
    for key, pattern in SECTION_PATTERNS:
        if pattern.match(clean):
            return key
    # ALL CAPS headers (with or without spaces)
    upper_key = re.sub(r"[^A-Z]", "", clean.upper())
    upper_map = {
        "EXPERIENCE": "experience",
        "WORKEXPERIENCE": "experience",
        "PROFESSIONALEXPERIENCE": "experience",
        "INTERNSHIP": "experience",
        "INTERNSHIPS": "experience",
        "EDUCATION": "education",
        "EDUCATIONALQUALIFICATION": "education",
        "EDUCATIONALBACKGROUND": "education",
        "SKILLS": "skills",
        "TECHNICALSKILLS": "skills",
        "CORECOMPETENCIES": "skills",
        "PROJECTS": "projects",
        "ACADEMICPROJECTS": "projects",
        "CERTIFICATIONS": "certifications",
        "ACHIEVEMENTS": "achievements",
        "SUMMARY": "summary",
        "PROFESSIONALSUMMARY": "summary",
    }
    if upper_key in upper_map:
        return upper_map[upper_key]
    if clean.isupper() and 3 <= len(clean) <= 50:
        return upper_map.get(upper_key)
    return None


def merge_section_text(sections: Dict[str, str], *keys: str) -> str:
    """Combine multiple section buckets (e.g. experience + internship)."""
    parts = [sections[k].strip() for k in keys if sections.get(k, "").strip()]
    return "\n\n".join(parts)


def split_sections(lines: List[str], full_text: str | None = None) -> Dict[str, str]:
    """
    Partition resume lines into named sections.

    When full_text is provided, delegates to document_intelligence for
    structure-aware segmentation (header isolation, contact sanitization).

    Returns dict: section_key → joined text content
    """
    if full_text:
        from app.document_intelligence.section_segmenter import segment_document

        return segment_document(full_text).sections

    buckets: Dict[str, List[str]] = {}
    current = "header"
    buckets[current] = []

    for line in lines:
        section_key = is_section_header(line)
        if section_key:
            current = section_key
            buckets.setdefault(current, [])
        else:
            buckets.setdefault(current, []).append(line)

    return {k: "\n".join(v).strip() for k, v in buckets.items() if v}


def split_blocks(section_text: str, min_len: int = 8) -> List[str]:
    """Split section into entry blocks (blank line or bullet clusters)."""
    if not section_text:
        return []
    raw_blocks = re.split(r"\n{2,}", section_text)
    blocks: List[str] = []
    for block in raw_blocks:
        block = block.strip()
        if len(block) >= min_len:
            blocks.append(block)
    return blocks


def _line_looks_like_role_header(line: str) -> bool:
    """Short non-bullet line that likely starts a new job entry."""
    if not line or len(line) > 120:
        return False
    if line.startswith(("-", "•", "*")) or BULLET_RE.match(line):
        return False
    if DATE_RANGE_RE.search(line) and len(line) < 90:
        return False
    lower = line.lower()
    if any(kw in lower for kw in ROLE_KEYWORDS):
        return True
    # Title Case role line (e.g. "Software Developer Intern")
    words = line.split()
    if 2 <= len(words) <= 8 and sum(1 for w in words if w[:1].isupper()) >= max(1, len(words) - 1):
        if not any(k in lower for k in ("university", "college", "bachelor", "master", "cgpa", "gpa")):
            return True
    return False


def _is_experience_entry_boundary(line: str, current_lines: List[str]) -> bool:
    """Detect start of a new job within a single experience section."""
    if not current_lines:
        return False
    stripped = line.strip()
    if not stripped:
        return False

    if DATE_RANGE_RE.search(stripped) and len(stripped) < 100:
        prior = "\n".join(current_lines[-6:])
        if DATE_RANGE_RE.search(prior) or len(current_lines) >= 4:
            return True

    if re.match(r"^(19|20)\d{2}\s*[-–—]\s*(19|20)\d{2}\s*$", stripped):
        return True
    if re.match(r"^(19|20)\d{2}\s*$", stripped) and len(current_lines) >= 3:
        return True

    if len(current_lines) >= 3 and _line_looks_like_role_header(stripped):
        bodyish = sum(
            1
            for ln in current_lines[-5:]
            if ln.startswith(("-", "•", "*")) or BULLET_RE.match(ln)
        )
        if bodyish >= 1 or DATE_RANGE_RE.search("\n".join(current_lines)):
            return True
    return False


def split_experience_blocks(section_text: str, min_len: int = 8) -> List[str]:
    """
    Split work experience into one block per job.

    Handles resumes that use single newlines between roles (no blank line gap).
    """
    if not section_text or not section_text.strip():
        return []

    blocks = split_blocks(section_text, min_len=min_len)
    date_markers = len(DATE_RANGE_RE.findall(section_text))
    year_lines = len(re.findall(r"(?m)^\s*(19|20)\d{2}\s*[-–—]?\s*(?:\d{4}|Present|Current)?\s*$", section_text, re.I))

    need_subsplit = len(blocks) <= 1 and (date_markers + year_lines) >= 2
    if not need_subsplit and len(blocks) > 1:
        return blocks

    lines = [ln.rstrip() for ln in section_text.splitlines()]
    chunks: List[List[str]] = []
    current: List[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current and current[-1] != "":
                current.append("")
            continue

        if _is_experience_entry_boundary(stripped, current):
            if current:
                chunks.append([ln for ln in current if ln.strip()])
            current = [stripped]
        else:
            current.append(stripped)

    if current:
        chunks.append([ln for ln in current if ln.strip()])

    if len(chunks) > 1:
        return ["\n".join(c) for c in chunks if len("\n".join(c).strip()) >= min_len]

    if blocks:
        return blocks
    text = section_text.strip()
    return [text] if len(text) >= min_len else []


def split_education_blocks(section_text: str, min_len: int = 8) -> List[str]:
    """Split education when multiple degrees are listed without double newlines."""
    from app.ai_engine.resume_intelligence.patterns import DEGREE_KEYWORDS

    if not section_text or not section_text.strip():
        return []

    blocks = split_blocks(section_text, min_len=min_len)
    if len(blocks) > 1:
        return blocks

    lines = [ln.strip() for ln in section_text.splitlines() if ln.strip()]
    chunks: List[List[str]] = []
    current: List[str] = []

    for line in lines:
        is_degree = any(k in line.lower() for k in DEGREE_KEYWORDS)
        if is_degree and current and len(current) >= 2:
            chunks.append(current)
            current = [line]
        else:
            current.append(line)

    if current:
        chunks.append(current)

    if len(chunks) > 1:
        return ["\n".join(c) for c in chunks if len("\n".join(c).strip()) >= min_len]
    return blocks if blocks else ([section_text.strip()] if section_text.strip() else [])


def extract_bullets(block: str) -> List[str]:
    lines = block.splitlines()
    bullets: List[str] = []
    current: List[str] = []
    for line in lines:
        if BULLET_RE.match(line) or line.startswith("- "):
            if current:
                bullets.append(" ".join(current))
            current = [BULLET_RE.sub("", line).strip()]
        elif current:
            current.append(line.strip())
        elif line.strip():
            bullets.append(line.strip())
    if current:
        bullets.append(" ".join(current))
    return bullets
