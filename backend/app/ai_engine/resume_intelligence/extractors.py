"""
Entity extractors — personal, education, experience, projects, certs, achievements, skills, domains.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional

from app.ai_engine.resume_intelligence.confidence import (
    combine_scores,
    score_inference,
    score_regex_match,
    score_section_context,
)
from app.ai_engine.resume_intelligence.models import (
    AchievementRecord,
    CertificationRecord,
    CodingProfile,
    CategorizedSkills,
    EducationRecord,
    ExperienceRecord,
    PersonalInfo,
    ProjectRecord,
)
from app.ai_engine.resume_intelligence.patterns import (
    CGPA_RE,
    CODING_PROFILE_PATTERNS,
    DATE_RANGE_RE,
    DEGREE_KEYWORDS,
    EMAIL_RE,
    GITHUB_RE,
    LINKEDIN_RE,
    NAME_STOPWORDS,
    PHONE_RE,
    ROLE_KEYWORDS,
    UNIVERSITY_KEYWORDS,
    URL_RE,
    YEAR_RE,
)
from app.ai_engine.resume_intelligence.section_parser import (
    extract_bullets,
    split_blocks,
    split_education_blocks,
    split_experience_blocks,
)
from app.document_intelligence.header_detector import (
    is_contact_line,
    is_likely_experience_block_header,
)
from app.ai_engine.resume_intelligence.normalization import (
    clean_email,
    clean_section_text,
    filter_responsibilities,
    is_section_header_line,
    normalize_skill,
)
from app.ai_engine.resume_intelligence.spacy_nlp import extract_org_person_hints
from app.utils.skill_categories import SKILL_CATEGORIES, SOFT_SKILL_PHRASES, all_categorized_skills, skills_by_length

DOMAIN_RULES: list[tuple[str, list[str]]] = [
    ("Full Stack Development", ["react", "node.js", "javascript", "django", "fastapi", "full stack"]),
    ("AI/ML", ["machine learning", "deep learning", "tensorflow", "pytorch", "nlp", "computer vision"]),
    ("Cloud Computing", ["aws", "azure", "gcp", "kubernetes", "terraform", "docker"]),
    ("Cybersecurity", ["security", "penetration", "cryptography", "siem", "firewall"]),
    ("Data Science", ["data science", "pandas", "tableau", "statistics", "data analysis", "spark"]),
    ("DevOps", ["devops", "ci/cd", "jenkins", "ansible", "kubernetes"]),
    ("Mobile Development", ["android", "ios", "flutter", "react native", "swift", "kotlin"]),
    ("Aerospace Engineering", [
        "aerodynamics", "ansys", "nastran", "patran", "catia", "structural analysis",
        "propulsion", "aircraft", "aeronautical", "finite element",
    ]),
    ("Mechanical Engineering", [
        "solidworks", "autocad", "mechanical design", "fea", "manufacturing", "hvac",
    ]),
]

# ALL-CAPS acronyms in skills sections (validated via normalize_skill + vocabulary)
FREEFORM_SKILL_RE = re.compile(r"\b([A-Z][A-Z0-9\+#.-]{2,18})\b")
VOCABULARY = all_categorized_skills()


def _first_match(pattern: re.Pattern[str], text: str) -> Optional[str]:
    m = pattern.search(text)
    return m.group(0).strip() if m else None


def _match_skills_in_text(text: str, vocabulary: frozenset[str] | None = None) -> List[str]:
    """Vocabulary-only matching with word boundaries."""
    vocab = vocabulary or VOCABULARY
    lower = text.lower()
    found: set[str] = set()
    for skill in sorted(vocab, key=len, reverse=True):
        pat = re.compile(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", re.I)
        if pat.search(lower):
            norm = normalize_skill(skill)
            if norm:
                found.add(norm)
    return sorted(found, key=lambda s: (-len(s), s))


def extract_personal_info(text: str, header_lines: List[str], sections: Dict[str, str]) -> PersonalInfo:
    email = clean_email(text) or _first_match(EMAIL_RE, text)
    if email:
        email = clean_email(email) or email
    phone = None
    for m in PHONE_RE.finditer(text):
        raw = m.group(0).strip()
        digits = re.sub(r"\D", "", raw)
        if 10 <= len(digits) <= 15:
            phone = raw
            break

    linkedin = _first_match(LINKEDIN_RE, text)
    github = _first_match(GITHUB_RE, text)
    portfolio = None
    for m in URL_RE.finditer(text):
        url = m.group(0)
        if "linkedin.com" not in url.lower() and "github.com" not in url.lower():
            portfolio = url
            break

    name = _extract_name(header_lines, email)
    headline = _extract_headline(header_lines, name)
    location = _extract_location(header_lines)

    ner = extract_org_person_hints("\n".join(header_lines[:8]))
    if not name and ner["persons"]:
        name = ner["persons"][0]

    conf = combine_scores(
        score_regex_match(bool(email)),
        score_regex_match(bool(phone)),
        score_inference(1 if name else 0, 1),
        score_section_context(True, 0.7),
    )

    return PersonalInfo(
        full_name=name,
        email=email.lower() if email else None,
        phone=phone,
        linkedin=linkedin,
        github=github,
        portfolio=portfolio,
        location=location,
        headline=headline,
        confidence=conf,
    )


def _extract_name(header_lines: List[str], email: Optional[str]) -> Optional[str]:
    labeled = re.compile(r"^name\s*:\s*(.+)$", re.I)
    for line in header_lines[:8]:
        m = labeled.match(line)
        if m:
            return _clean_name(m.group(1))
    for line in header_lines[:6]:
        lower = line.lower()
        if any(w in lower for w in NAME_STOPWORDS):
            continue
        if EMAIL_RE.search(line) or PHONE_RE.search(line) or URL_RE.search(line):
            continue
        if "@" in line or "|" in line or len(line) > 70:
            continue
        words = line.split()
        if 2 <= len(words) <= 5 and sum(w[0].isupper() for w in words) >= len(words) - 1:
            return _clean_name(line)
    if email:
        local = email.split("@")[0].replace(".", " ").replace("_", " ")
        if 2 <= len(local.split()) <= 4:
            return local.title()
    return None


def _clean_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).title()


def _extract_headline(header_lines: List[str], name: Optional[str]) -> Optional[str]:
    for line in header_lines[1:8]:
        if name and line.lower() == name.lower():
            continue
        if EMAIL_RE.search(line) or PHONE_RE.search(line) or URL_RE.search(line):
            continue
        if any(kw in line.lower() for kw in ROLE_KEYWORDS):
            return line
    return None


def _extract_location(header_lines: List[str]) -> Optional[str]:
    loc_re = re.compile(
        r"^[A-Z][a-zA-Z\s,.-]+,\s*[A-Z]{2,}(?:\s+\d{5})?$|"
        r"^[A-Z][a-zA-Z\s,.-]+,\s*[A-Z][a-zA-Z\s]+$",
    )
    for line in header_lines[1:8]:
        if EMAIL_RE.search(line) or PHONE_RE.search(line) or URL_RE.search(line):
            continue
        normalized = re.sub(r",\s*", ", ", line)
        if loc_re.match(normalized) and len(normalized) < 80:
            return normalized
        if re.match(r"^[A-Za-z]+,\s*[A-Za-z]+,\s*[A-Za-z]+$", normalized):
            return normalized
    return None


# Patterns that identify a professional summary paragraph rather than an education block
_SUMMARY_PATTERNS = re.compile(
    r"\b("
    r"student\s+and|hands-on|developer\s+with|engineer\s+with|"
    r"seeking\s+(a|an)\s+|motivated\s+\w+|passionate\s+\w+|"
    r"experienced\s+in\s+developing|results-driven|detail-oriented"
    r")\b",
    re.I,
)


def _block_looks_like_summary(lines: List[str]) -> bool:
    """Return True when this block is clearly prose (summary/experience), not education."""
    if not lines:
        return False
    first = lines[0]
    # Any first line longer than 120 chars is a prose sentence, not a degree title
    if len(first) > 120:
        return True
    # Full block > 600 chars with no CGPA or year is prose
    full = " ".join(lines)
    if len(full) > 600 and not CGPA_RE.search(full) and not YEAR_RE.search(full):
        return True
    # Contains phrasing typical of professional summaries
    if _SUMMARY_PATTERNS.search(first):
        return True
    return False


def extract_education(section_text: str) -> List[EducationRecord]:
    if not section_text:
        return []
    section_text = clean_section_text(section_text)
    records: List[EducationRecord] = []
    for block in split_education_blocks(section_text):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        # Skip blocks that look like professional summaries or prose paragraphs
        if _block_looks_like_summary(lines):
            continue
        degree_line = next(
            (ln for ln in lines if any(k in ln.lower() for k in DEGREE_KEYWORDS)),
            lines[0],
        )
        inst_line = next(
            (ln for ln in lines if any(k in ln.lower() for k in UNIVERSITY_KEYWORDS)),
            lines[1] if len(lines) > 1 else None,
        )
        cgpa_m = CGPA_RE.search(block)
        year_m = YEAR_RE.search(block)
        spec = None
        for ln in lines:
            if re.search(r"\b(in|specialization|major)\b", ln, re.I) and ln != degree_line:
                if len(ln) <= 120:  # guard: spec must be a short label, not a sentence
                    spec = ln
                break

        is_univ = inst_line and any(k in inst_line.lower() for k in UNIVERSITY_KEYWORDS)
        records.append(
            EducationRecord(
                degree=degree_line[:255] if degree_line else None,
                specialization=spec[:255] if spec else None,
                college=inst_line if inst_line and not is_univ else None,
                university=inst_line if is_univ else None,
                cgpa=cgpa_m.group(1) if cgpa_m else None,
                graduation_year=year_m.group(0) if year_m else None,
                raw=block,
                confidence=combine_scores(score_section_context(True), score_inference(2)),
            )
        )
    return records[:10]


def _parse_role_company_lines(lines: List[str]) -> tuple[Optional[str], Optional[str], List[str]]:
    """Split header lines from body; detect role vs company vs date line."""
    header: List[str] = []
    body_start = 0
    for i, ln in enumerate(lines):
        if DATE_RANGE_RE.search(ln) or re.match(r"^(19|20)\d{2}$", ln.strip()):
            header.append(ln)
            body_start = i + 1
            break
        if i < 3 and not ln.startswith(("-", "•", "*")):
            header.append(ln)
            body_start = i + 1
        else:
            break

    role, company = None, None
    content_lines = lines[body_start:] if body_start else lines

    non_date_headers = [h for h in header if not DATE_RANGE_RE.search(h) and not re.match(r"^(19|20)\d{2}$", h.strip())]
    if len(non_date_headers) >= 2:
        role, company = non_date_headers[0], non_date_headers[1]
    elif len(non_date_headers) == 1:
        if re.search(r"\s+at\s+", non_date_headers[0], re.I):
            parts = re.split(r"\s+at\s+", non_date_headers[0], maxsplit=1, flags=re.I)
            role, company = parts[0], parts[1] if len(parts) > 1 else None
        else:
            role = non_date_headers[0]
    elif content_lines:
        first = content_lines[0]
        if re.search(r"\s+at\s+", first, re.I):
            parts = re.split(r"\s+at\s+", first, maxsplit=1, flags=re.I)
            role, company = parts[0], parts[1] if len(parts) > 1 else None
            content_lines = content_lines[1:]

    return role, company, content_lines


def _is_invalid_experience_block(block: str, lines: List[str]) -> bool:
    """Drop contact/header fragments mis-segmented as experience."""
    if not lines:
        return True
    if len(lines) == 1 and is_contact_line(lines[0]):
        return True
    if all(is_contact_line(ln) for ln in lines[: min(2, len(lines))]):
        return True
    if not is_likely_experience_block_header(lines[:3]):
        joined = " ".join(lines[:2]).lower()
        if "@" in joined and not any(kw in joined for kw in ROLE_KEYWORDS):
            return True
    return False


def extract_experience(section_text: str, all_skills: frozenset[str]) -> List[ExperienceRecord]:
    section_text = clean_section_text(section_text)
    records: List[ExperienceRecord] = []
    for block in split_experience_blocks(section_text):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip() and not is_section_header_line(ln)]
        if not lines or _is_invalid_experience_block(block, lines):
            continue
        duration_m = DATE_RANGE_RE.search(block)
        bullets = extract_bullets(block)
        techs = _match_skills_in_text(block, all_skills)

        role, company, remainder = _parse_role_company_lines(lines)
        responsibilities = bullets if bullets else remainder
        responsibilities = filter_responsibilities(
            responsibilities if isinstance(responsibilities, list) else list(remainder)
        )
        achievements = [
            b for b in responsibilities
            if re.search(r"\b(award|won|achiev|rank|top\s+\d|star\s+of)\b", b, re.I)
        ]
        if achievements:
            responsibilities = [b for b in responsibilities if b not in achievements]

        records.append(
            ExperienceRecord(
                company_name=company,
                role=role,
                duration=duration_m.group(0) if duration_m else None,
                responsibilities=responsibilities,
                technologies=techs,
                raw=block,
                confidence=combine_scores(score_section_context(True), score_inference(len(lines))),
            )
        )
        if achievements and records:
            records[-1].responsibilities.extend(
                [f"[Achievement] {a}" for a in achievements[:3]]
            )
    return records[:20]


def extract_projects(section_text: str, all_skills: frozenset[str]) -> List[ProjectRecord]:
    section_text = clean_section_text(section_text)
    records: List[ProjectRecord] = []
    for block in split_blocks(section_text):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip() and not is_section_header_line(ln)]
        if not lines or (len(lines) == 1 and is_contact_line(lines[0])):
            continue
        duration_m = DATE_RANGE_RE.search(block) or (
            YEAR_RE.search(lines[1]) if len(lines) > 1 else None
        )
        gh = _first_match(GITHUB_RE, block)
        live = None
        for m in URL_RE.finditer(block):
            u = m.group(0)
            if "github.com" not in u.lower():
                live = u
                break

        title = lines[0]
        desc_lines = lines[1:]
        if duration_m and len(lines) > 1 and DATE_RANGE_RE.search(lines[1] or ""):
            desc_lines = lines[2:]

        records.append(
            ProjectRecord(
                project_name=title,
                duration=duration_m.group(0) if duration_m else None,
                description=" ".join(desc_lines[:4])[:1500] if desc_lines else None,
                technologies=_match_skills_in_text(block, all_skills),
                github_link=gh,
                live_link=live,
                raw=block,
                confidence=combine_scores(score_section_context(True), score_inference(len(lines))),
            )
        )
    return records[:15]


def extract_certifications(section_text: str, all_skills: frozenset[str]) -> List[CertificationRecord]:
    records = []
    # Known certification / course issuers — general + domain-specific
    _ISSUERS = (
        # Online learning platforms
        "coursera", "udemy", "edx", "nptel", "swayam", "linkedin learning",
        "pluralsight", "udacity", "skillshare", "simplilearn",
        # Cloud / tech vendors
        "aws", "google", "microsoft", "oracle", "ibm", "cisco", "redhat",
        "salesforce", "adobe", "nvidia",
        # Aerospace / engineering bodies
        "isro", "nasa", "aiaa", "sae international", "sae", "asme", "ieee",
        "ansys", "autodesk", "dassault", "siemens", "ptc",
        # Academic / competitive
        "nptel", "iit", "mit", "stanford",
    )
    if not section_text:
        return records
    for block in split_blocks(section_text, min_len=5):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        date_m = DATE_RANGE_RE.search(block) or YEAR_RE.search(block)
        lower = block.lower()
        issuer = next((ln for ln in lines if any(iss in ln.lower() for iss in _ISSUERS)), None)
        # Fall back: first line with "by", "from", "issued by" patterns
        if not issuer:
            for ln in lines[1:]:
                if re.search(r"\b(by|from|issued\s+by|offered\s+by)\b", ln, re.I):
                    issuer = ln
                    break
        records.append(
            CertificationRecord(
                title=lines[0][:512],
                issuer=issuer,
                issue_date=date_m.group(0) if date_m else None,
                related_skills=_match_skills_in_text(block, all_skills)[:8],
                raw=block,
                confidence=score_section_context(True),
            )
        )
    return records[:15]


def extract_achievements(section_text: str) -> List[AchievementRecord]:
    records = []
    # Achievement type keywords — including aerospace/engineering internship awards
    categories = {
        "hackathon":  ("hackathon", "hackathons", "ideathon", "thon"),
        "ranking":    ("rank", "ranking", "top ", "place", "position", "1st", "2nd", "3rd"),
        "award":      ("award", "winner", "won", "prize", "medal", "recognition",
                       "aviation fest", "fest award", "best paper", "excellence"),
        "scholarship": ("scholarship", "fellowship", "stipend", "grant"),
        "internship": ("internship", "intern", "isro", "nasa", "sae", "aiaa", "drdo", "hal",
                       "propulsion", "rocket", "space", "robotics internship"),
        "publication": ("published", "paper", "journal", "conference", "research paper"),
        "coding":     ("leetcode", "codechef", "hackerrank", "competitive programming", "kaggle",
                       "codeforces"),
        "certification": ("certified", "certification", "certificate"),
    }
    if not section_text:
        return records
    for block in split_blocks(section_text, min_len=5):
        lower = block.lower()
        cat = "general"
        for key, kws in categories.items():
            if any(k in lower for k in kws):
                cat = key
                break
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        records.append(
            AchievementRecord(
                title=lines[0][:512] if lines else block[:100],
                category=cat,
                description=block if len(lines) <= 1 else "\n".join(lines[1:]),
                raw=block,
                confidence=score_section_context(True),
            )
        )
    return records[:15]


def extract_coding_profiles(text: str) -> List[CodingProfile]:
    profiles: List[CodingProfile] = []
    for platform, pattern in CODING_PROFILE_PATTERNS:
        m = pattern.search(text)
        if m:
            profiles.append(CodingProfile(platform=platform, url=m.group(0), confidence=0.92))
    return profiles


def _extract_caps_from_skills_section(skills_section: str, known: set[str]) -> set[str]:
    """Only accept ALL-CAPS tokens that validate against vocabulary."""
    found: set[str] = set()
    for m in FREEFORM_SKILL_RE.finditer(skills_section):
        norm = normalize_skill(m.group(1))
        if norm and norm in VOCABULARY and norm not in known:
            found.add(norm)
    return found


def classify_skills(full_text: str, skills_section: str) -> CategorizedSkills:
    """
    Categorized skill extraction — vocabulary-first, skills-section for acronyms.

    Full resume text is NOT scanned for freeform tokens (prevents false positives).
    """
    skills_section = clean_section_text(skills_section)
    # Vocabulary match: skills section + full text (no freeform on full text)
    scan_lower = f"{skills_section}\n{full_text}".lower()
    result = CategorizedSkills()
    known: set[str] = set()

    for category in SKILL_CATEGORIES:
        if category == "engineering":
            continue
        matched: List[str] = []
        for skill in skills_by_length(category):
            pat = re.compile(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", re.I)
            if pat.search(scan_lower):
                norm = normalize_skill(skill)
                if norm:
                    matched.append(norm)
                    known.add(norm)
        setattr(result, category, sorted(set(matched), key=lambda s: (-len(s), s)))

    # Validated acronyms from skills section only (ANSYS, CFD, etc.)
    if skills_section:
        caps = _extract_caps_from_skills_section(skills_section, known)
        tools = set(result.tools)
        for c in caps:
            if c in SKILL_CATEGORIES.get("tools", frozenset()):
                tools.add(c)
        result.tools = sorted(tools, key=lambda s: (-len(s), s))

    extra_soft: set[str] = set()
    for phrase in sorted(SOFT_SKILL_PHRASES, key=len, reverse=True):
        pat = re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", re.I)
        if pat.search(scan_lower):
            norm = normalize_skill(phrase)
            if norm:
                extra_soft.add(norm)
    result.soft_skills = sorted(extra_soft)
    result.engineering = list(result.tools)  # legacy
    return result


def infer_domains(skills: CategorizedSkills, text: str) -> List[str]:
    flat = set(skills.flat_list())
    lower = text.lower()
    domains: List[str] = []
    for domain, triggers in DOMAIN_RULES:
        score = sum(1 for t in triggers if t in flat or t in lower)
        if score >= 2 or (score >= 1 and any(t in lower for t in triggers[:2])):
            domains.append(domain)
    return domains[:6]


def extract_soft_skills_list(skills: CategorizedSkills) -> List[str]:
    return list(skills.soft_skills)
