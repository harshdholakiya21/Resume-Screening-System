"""
Centralized NLP normalization for recruiter-grade extraction quality.

Pipeline stage: raw extractors → normalize/clean/validate → post_processor → API/DB

Responsibilities:
  - Reject false-positive skills (section names, dates, fragments)
  - Normalize tokens for deduplication
  - Clean emails broken by PDF spacing
  - Deduplicate education / experience / project records
"""

from __future__ import annotations

import logging
import re
import unicodedata
from typing import Any, Callable, Iterable, List, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")

# --- Skill rejection lists ---

SECTION_HEADER_TOKENS = frozenset({
    "summary", "professional summary", "profile", "objective", "about",
    "experience", "work experience", "employment", "internship", "internships",
    "education", "educational background", "academic background",
    "skills", "technical skills", "core competencies", "expertise",
    "projects", "personal projects", "academic projects",
    "certifications", "certificates", "achievements", "awards", "honors",
    "activities", "interests", "hobbies", "references", "contact",
    "training", "coursework", "publications",
})

ENGLISH_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "as", "is", "was", "are", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could", "should",
    "may", "might", "must", "shall", "can", "need", "dare", "ought", "used",
    "i", "we", "you", "he", "she", "it", "they", "me", "him", "her", "us", "them",
    "my", "your", "our", "their", "this", "that", "these", "those", "am",
    "all", "each", "few", "more", "most", "other", "some", "such", "no", "nor",
    "not", "only", "own", "same", "so", "than", "too", "very", "just", "also",
    "now", "new", "old", "high", "low", "good", "best", "well", "back", "still",
    "vs", "etc", "eg", "ie", "mr", "ms", "dr", "prof",
})

INVALID_SKILL_EXACT = frozenset({
    "b", "b.", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o",
    "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z",
    "ci", "cd", "db", "ui", "ux", "os", "it", "ai", "ml", "hr", "pm", "qa",
    "na", "n/a", "tbd", "present", "current", "remote", "onsite", "hybrid",
    "india", "usa", "uk", "uae", "linkedin", "github", "portfolio", "email",
    "phone", "male", "female", "jan", "feb", "mar", "apr", "may", "jun",
    "jul", "aug", "sep", "oct", "nov", "dec",
    # Personal attributes and soft-skill filler that appear in skills sections
    "adaptability", "collaboration", "communication", "teamwork", "leadership",
    "problem solving", "problem-solving", "time management", "attention to detail",
    "critical thinking", "decision making", "creativity", "work ethic",
    "interpersonal skills", "multitasking", "quick learner", "fast learner",
    "team player", "self motivated", "self-motivated", "detail oriented",
    # OCR fragments & weak abbreviations that pass the length check
    "fea",   # Finite Element Analysis — domain-specific; use "finite element analysis"
    "oop",   # OOP concept, not a recruiter skill token
    "oops",  # same
    "dsa",   # Data Structures & Algorithms — colloquial; not a canonical skill
    "jdbc",  # low-signal standalone; use "Java" or specific DB adapter
    "sdlc",  # lifecycle concept, not a skill token
    "es6", "es5", "es7", "es8", "es2015", "es2016",  # JS version tags, not skills
    "erd",   # Entity-Relationship Diagram — concept, not skill
    "otp",   # One-Time Password — concept
    "orm",   # Object-Relational Mapping — concept; prefer "Hibernate", "SQLAlchemy"
    "mvc",   # Architecture pattern — too generic
    "mvp",   # Architecture pattern
    "spa",   # Single Page Application — architecture term
    "dom",   # Document Object Model — concept
    "ide",   # Generic tool category
    "lms",   # Learning Management System — product category
    "cms",   # Content Management System — product category
    "sso",   # Single Sign-On — concept
    "rbac",  # Role-Based Access Control — concept
    "tdd",   # Test-Driven Development — methodology; prefer "agile"
    "bdd",   # Behaviour-Driven Development
    "ddd",   # Domain-Driven Design
    "fluent",  # ambiguous: ANSYS Fluent vs English fluency — reject; use full name
})

YEAR_ONLY_RE = re.compile(r"^(19|20)\d{2}$")
PARTIAL_TOKEN_RE = re.compile(r"^[a-z]{1,2}\.?$")
EMAIL_LOCAL_RE = re.compile(r"^[a-z0-9._+-]+$")

# Human-language proficiency tokens that appear in resume "skills" sections
# but are NOT technical skills (e.g. "Hindi", "English", "Gujarati", "French")
_HUMAN_LANGUAGES = frozenset({
    "english", "hindi", "gujarati", "marathi", "punjabi", "bengali", "tamil",
    "telugu", "kannada", "malayalam", "urdu", "odia", "assamese", "sanskrit",
    "french", "german", "spanish", "portuguese", "italian", "chinese",
    "mandarin", "japanese", "korean", "arabic", "russian", "dutch",
    "swedish", "danish", "norwegian", "turkish", "polish", "ukrainian",
    "persian", "farsi", "swahili", "indonesian", "malay", "thai", "vietnamese",
})

SKILL_ALIASES = {
    "react.js": "react",
    "reactjs": "react",
    "node": "node.js",
    "nodejs": "node.js",
    "postgres": "postgresql",
    "mongo": "mongodb",
    "k8s": "kubernetes",
    "amazon web services": "aws",
    "gcp": "google cloud",
    "ml": "machine learning",
    "dl": "deep learning",
    "nlp": "natural language processing",
    "ci/cd": "ci/cd",
    "c sharp": "c#",
    "cplusplus": "c++",
}


def normalize_skill(token: str) -> Optional[str]:
    """
    Normalize and validate a single skill token.

    Returns None if token should be rejected (logged at debug).
    """
    if not token or not str(token).strip():
        return None

    raw = str(token).strip()
    skill = unicodedata.normalize("NFKC", raw).lower()
    skill = re.sub(r"\s+", " ", skill).strip(" .,;|•·-–—")
    skill = SKILL_ALIASES.get(skill, skill)

    if not _is_valid_skill_token(skill, raw_context=raw):
        logger.debug("Rejected skill token: %r", raw)
        return None

    return skill


def _is_valid_skill_token(skill: str, raw_context: str = "") -> bool:
    if len(skill) < 2 and skill not in {"c#", "c++", "r", "go"}:
        return False
    if len(skill) > 48:
        return False
    if skill in SECTION_HEADER_TOKENS or skill in ENGLISH_STOPWORDS or skill in INVALID_SKILL_EXACT:
        return False
    if YEAR_ONLY_RE.match(skill):
        return False
    if PARTIAL_TOKEN_RE.match(skill):
        return False
    if skill.replace(".", "").replace("+", "").replace("#", "").isdigit():
        return False
    # Reject tokens that are mostly non-alphanumeric
    alnum = sum(c.isalnum() or c in "+#" for c in skill)
    if alnum < len(skill) * 0.6:
        return False
    # Section header substring
    for header in SECTION_HEADER_TOKENS:
        if skill == header or skill.startswith(header + " "):
            return False
    # Reject human language proficiency tokens (not technical skills)
    if skill in _HUMAN_LANGUAGES:
        return False
    # Reject category label lines ("Frameworks & Libraries: React.Js")
    # Check raw_context (original casing) so the colon-based heuristics work.
    _raw = raw_context if raw_context else skill
    from app.utils.entity_cleanup import is_section_label_token
    if is_section_label_token(_raw):
        return False
    # Likely email username (long alphanumeric no space)
    if "@" not in raw_context and EMAIL_LOCAL_RE.match(skill) and len(skill) > 6:
        if not _skill_in_vocabulary(skill):
            return False
    return True


def _skill_in_vocabulary(skill: str) -> bool:
    from app.utils.skill_categories import all_categorized_skills

    return skill in all_categorized_skills()


def normalize_skills_list(skills: Iterable[str]) -> List[str]:
    """Normalize, validate, dedupe preserving order."""
    seen: set[str] = set()
    out: List[str] = []
    for raw in skills:
        norm = normalize_skill(raw)
        if norm and norm not in seen:
            seen.add(norm)
            out.append(norm)
    return sorted(out, key=lambda s: (-len(s), s))


def clean_email(text: str) -> Optional[str]:
    """
    Extract and repair emails broken by PDF spacing.

    Delegates to entity_cleanup.repair_email for split-username reconstruction.
    """
    if not text:
        return None

    from app.utils.entity_cleanup import repair_email

    email = repair_email(text)
    if email:
        logger.debug("Normalized email: %s", email)
    return email


def clean_section_text(text: str) -> str:
    """Strip noise lines and normalize whitespace in a section block."""
    if not text:
        return ""
    lines: List[str] = []
    for line in text.splitlines():
        ln = re.sub(r"\s+", " ", line).strip()
        if not ln:
            continue
        if is_section_header_line(ln):
            continue
        lines.append(ln)
    return "\n".join(lines)


def is_section_header_line(line: str) -> bool:
    clean = line.strip().rstrip(":").lower()
    if clean in SECTION_HEADER_TOKENS:
        return True
    if clean.isupper() and len(clean) < 40 and " " not in clean:
        return clean.replace(" ", "") in {
            "experience", "education", "skills", "projects", "summary", "certifications",
        }
    return False


def deduplicate_entities(
    items: List[T],
    key_fn: Callable[[T], tuple],
) -> List[T]:
    """Remove duplicate records by composite key, keep higher-confidence first."""
    seen: set[tuple] = set()
    out: List[T] = []
    # Sort by confidence desc if available
    sorted_items = sorted(
        items,
        key=lambda x: getattr(x, "confidence", 0) or 0,
        reverse=True,
    )
    for item in sorted_items:
        key = key_fn(item)
        if key in seen or not any(k for k in key if k):
            continue
        seen.add(key)
        out.append(item)
    return out


def education_dedupe_key(edu: Any) -> tuple:
    degree = (edu.degree or "").strip().lower()[:80]
    inst = (edu.university or edu.college or "").strip().lower()[:80]
    year = (edu.graduation_year or "").strip()
    return (degree, inst, year)


def experience_dedupe_key(exp: Any) -> tuple:
    company = (exp.company_name or "").strip().lower()[:80]
    role = (exp.role or "").strip().lower()[:80]
    duration = (exp.duration or "").strip().lower()[:40]
    return (company, role, duration)


def project_dedupe_key(proj: Any) -> tuple:
    name = (proj.project_name or "").strip().lower()[:80]
    return (name,)


def filter_responsibilities(lines: List[str]) -> List[str]:
    """Drop header-like or junk bullet lines."""
    out: List[str] = []
    for ln in lines:
        clean = ln.strip()
        if len(clean) < 8:
            continue
        if is_section_header_line(clean):
            continue
        if YEAR_ONLY_RE.match(clean):
            continue
        out.append(clean)
    return out[:12]


def reject_name_as_skill(skill: str, candidate_name: Optional[str]) -> bool:
    if not candidate_name:
        return False
    name_parts = {p.lower() for p in candidate_name.split() if len(p) > 2}
    return skill.lower() in name_parts
