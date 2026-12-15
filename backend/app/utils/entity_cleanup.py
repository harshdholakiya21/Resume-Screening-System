"""
Entity and token cleanup — email repair, engineering terms, quality filters.

Runs after PDF normalization, before section parsing / ontology matching.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

# --- Engineering / aerospace canonical display forms ---
ENGINEERING_TERM_MAP: Dict[str, str] = {
    # CATIA variants
    "catia v5": "CATIA V5",
    "catiav5": "CATIA V5",
    "catia v 5": "CATIA V5",
    "catiav 5": "CATIA V5",
    "catia": "CATIA V5",
    # ANSYS variants
    "ansys": "ANSYS",
    "ansys fluent": "ANSYS Fluent",
    "ansys workbench": "ANSYS Workbench",
    "ansys mechanical": "ANSYS Mechanical",
    # Solvers
    "nastran": "NASTRAN",
    "patran": "PATRAN",
    "star ccm": "STAR-CCM+",
    "star-ccm+": "STAR-CCM+",
    "abaqus": "ABAQUS",
    # Analysis methods
    "cfd": "CFD",
    "fea": "FEA",
    "finite element analysis": "Finite Element Analysis",
    "finite element": "Finite Element Analysis",
    "finite element method": "Finite Element Analysis",
    "computational fluid dynamics": "CFD",
    # Domains
    "flight mechanics": "Flight Mechanics",
    "aerodynamics": "Aerodynamics",
    "propulsion": "Propulsion",
    "avionics": "Avionics",
    "structural analysis": "Structural Analysis",
    "structural mechanics": "Structural Analysis",
    # CAD tools
    "solidworks": "SolidWorks",
    "solid works": "SolidWorks",
    "autocad": "AutoCAD",
    "matlab": "MATLAB",
    "simulink": "Simulink",
    "creo": "Creo",
    "creo parametric": "Creo Parametric",
    "nx": "Siemens NX",
    "siemens nx": "Siemens NX",
}

# Domain detection triggers (score-based)
_DOMAIN_SIGNALS: Dict[str, List[str]] = {
    "aerospace": [
        "aeronautical", "aerospace", "aircraft", "flight mechanics", "ansys",
        "nastran", "patran", "catia", "cfd", "fea", "structural analysis",
        "aerodynamic", "propulsion", "avionics",
    ],
    "mechanical": [
        "mechanical engineering", "thermodynamics", "hvac", "manufacturing",
        "solidworks", "creo", "gd&t",
    ],
    "software": [
        "software engineer", "full stack", "backend", "frontend", "react",
        "python", "java", "kubernetes", "aws", "docker", "api", "devops",
    ],
    "electrical": [
        "electrical engineering", "embedded", "fpga", "verilog", "pcb",
        "power systems", "control systems",
    ],
    "finance": ["financial", "accounting", "cfa", "investment banking", "excel modeling"],
    "healthcare": ["clinical", "patient care", "medical", "pharma", "hipaa"],
}

# Tokens to reject before ontology (OCR / fragmentation noise)
_INVALID_FRAGMENT_RE = re.compile(
    r"^(oops|oop|dsa|fea|ci|cd|ui|ux|vs|eg|ie|mr|ms|dr|prof|the|and|for|with)$",
    re.I,
)
_PARTIAL_OCR_RE = re.compile(r"^[a-z]{1,2}[.?]?$")
_MARKDOWN_LINK_RE = re.compile(r"\[([^\]]*)\]\((mailto:)?([^)]+)\)")
# Section labels mistaken as skills: "Frameworks & Libraries: React.Js"
# Also handles aerospace-style prefixes: "Simulation&Analysis: Ansys", "Cad&Design: CATIA"
_SECTION_LABEL_RE = re.compile(
    r"^("
    # Simple category words
    r"frameworks?|libraries?|tools?|technologies?|skills?|programming|"
    r"cloud|databases?|devops|methodolog(?:y|ies)|platforms?|languages?|"
    r"front.?end|back.?end|soft\s+skills?|technical|concepts?|"
    # Aerospace / engineering domain prefixes
    r"simulation|cad|design|aerospace|mechanical|propulsion|avionics|structural|"
    r"analysis|manufacturing|electrical|embedded|robotics|"
    # Compound forms: "Core Concepts", "Core Competencies", "Key Skills"
    r"core\s+(?:skills?|competencies?|concepts?|technical\s+skills?|aerospace)?|"
    r"key\s+skills?|"
    # Aerospace compound: "Simulation & Analysis", "CAD & Design", "Core Aerospace"
    r"(?:simulation|cad|design|analysis|structural|mechanical|electrical)"
    r"\s*(?:[&/]|and)\s*"
    r"(?:simulation|cad|design|analysis|structural|mechanical|electrical|tools?)?|"
    # Generic "X & Y" or "X and Y" multi-word labels
    r"(?:(?:frameworks?|libraries?|tools?|technologies?|databases?|languages?|platforms?|concepts?)"
    r"\s+(?:and|&)\s+"
    r"(?:frameworks?|libraries?|tools?|technologies?|databases?|languages?|platforms?|concepts?))"
    r")\s*"
    r"(?:[&:]\s*.+|:?\s*$)",
    re.I,
)
# Capture the part after a colon in a section label (for skill extraction)
_LABEL_COLON_RE = re.compile(
    r"^(?:"
    # Simple category labels
    r"frameworks?|libraries?|tools?|technologies?|skills?|cloud|databases?|"
    r"devops|methodolog(?:y|ies)|platforms?|languages?|concepts?|"
    # Multi-word (with optional connector words)
    r"programming(?:\s+(?:languages?|skills?))?|"
    r"technical(?:\s+(?:skills?|expertise))?|"
    r"front[\s-]?end(?:\s+development)?|"
    r"back[\s-]?end(?:\s+development)?|"
    r"soft\s+skills?|"
    # Aerospace / engineering domain prefixes (handle "Simulation&Analysis:", "Cad&Design:")
    r"simulation(?:\s*(?:[&/]|and)\s*(?:analysis|tools?))?|"
    r"cad(?:\s*(?:[&/]|and)\s*(?:design|cam|manufacturing))?|"
    r"design(?:\s*(?:[&/]|and)\s*(?:cad|analysis|tools?))?|"
    r"analysis(?:\s*(?:[&/]|and)\s*(?:simulation|tools?))?|"
    r"structural(?:\s*(?:[&/]|and)\s*(?:analysis|simulation))?|"
    r"aerospace(?:\s+(?:tools?|skills?|concepts?|software))?|"
    r"core\s+aerospace|"
    r"mechanical(?:\s+(?:design|tools?|skills?))?|"
    r"propulsion|avionics|manufacturing|electrical|embedded|robotics|"
    # Core / Key compound forms
    r"core\s+(?:skills?|competencies?|concepts?|technical\s+skills?)|"
    r"key\s+skills?|"
    # "X & Y" and "X and Y" compound labels (any two known category words)
    r"(?:(?:frameworks?|libraries?|tools?|technologies?|databases?|languages?|platforms?|concepts?)"
    r"\s+(?:and|&)\s+"
    r"(?:frameworks?|libraries?|tools?|technologies?|databases?|languages?|platforms?|concepts?))"
    r")\s*:\s*(.+)$",
    re.I,
)
_WEAK_ABBREVIATIONS = frozenset({
    "ci", "cd", "ui", "ux", "vs", "eg", "ie", "mr", "ms", "dr", "prof",
    "oop", "oops", "dsa", "api", "sql", "os", "it", "hr", "pm", "qa", "na",
})

EMAIL_STANDARD_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    re.IGNORECASE,
)
# Split email: "drashti 10125@gmail.com" or "drashti10125 @ gmail.com"
_EMAIL_BROKEN_RE = re.compile(
    r"(?:^|[\s|(\[]+)"
    r"([a-zA-Z][a-zA-Z0-9._%+-]{0,40})\s*"
    r"(?:\[)?\s*"
    r"([a-zA-Z0-9._%+-]*)\s*@\s*"
    r"([a-zA-Z0-9.-]+)\s*\.\s*"
    r"([a-zA-Z]{2,})",
    re.IGNORECASE,
)


@dataclass
class ResumeDomainHint:
    """Detected primary resume domain for ontology weighting."""

    primary: str = "general"
    scores: Dict[str, float] = field(default_factory=dict)
    confidence: float = 0.0


def detect_resume_domain(text: str) -> ResumeDomainHint:
    """Score resume text against multi-domain signals."""
    lower = text.lower()
    scores: Dict[str, float] = {}
    for domain, triggers in _DOMAIN_SIGNALS.items():
        score = sum(1 for t in triggers if t in lower)
        if score:
            scores[domain] = score
    if not scores:
        return ResumeDomainHint(primary="general", scores={}, confidence=0.0)

    primary = max(scores, key=scores.get)
    total = sum(scores.values()) or 1
    confidence = scores[primary] / total
    return ResumeDomainHint(primary=primary, scores=scores, confidence=confidence)


def strip_markdown_artifacts(text: str) -> str:
    """
    Remove markdown link syntax from copy-paste / PDF export artifacts.

    [drashti [10125@gmail.com](mailto:10125@gmail.com)] → drashti 10125@gmail.com
    """
    # Unwrap nested mailto links first (inner email visible)
    for _ in range(4):
        prev = text
        text = _MARKDOWN_LINK_RE.sub(r"\1 \3", text)
        if text == prev:
            break
    text = re.sub(r"mailto:", "", text, flags=re.I)
    # Bracket-wrapped local fragments: drashti [10125@gmail.com] / gohily [570@gmail.com]
    text = re.sub(
        r"([a-zA-Z][a-zA-Z0-9._%+-]{0,30})\s*\[\s*([0-9]*[a-zA-Z0-9._%+-]*@)",
        r"\1\2",
        text,
    )
    text = re.sub(r"\[([^\]]*@[^\]]+)\]", r"\1", text)
    return text


def repair_email(text: str) -> Optional[str]:
    """
    Reconstruct emails corrupted by PDF spacing or header formatting.

    Examples:
      drashti 10125@gmail.com -> drashti10125@gmail.com
      drashti [10125@gmail.com] -> drashti10125@gmail.com
      user @ domain . com -> user@domain.com
    """
    if not text:
        return None

    text = strip_markdown_artifacts(text)

    # Standard spacing repair around @ and TLD dots
    repaired = re.sub(
        r"([a-zA-Z0-9._%+-])\s*@\s*([a-zA-Z0-9.-]+)\s*\.\s*([a-zA-Z]{2,})",
        r"\1@\2.\3",
        text,
    )
    repaired = re.sub(
        r"([a-zA-Z0-9._%+-])\s*@\s*([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})",
        r"\1@\2",
        repaired,
    )

    # Glued local: "drashti 10125@gmail.com" — not job titles before the @
    _title_block = (
        "developer", "engineer", "manager", "analyst", "intern", "architect",
        "consultant", "director", "specialist", "student", "undergraduate",
    )
    for m in _EMAIL_BROKEN_RE.finditer(repaired):
        prefix, mid, host, tld = m.group(1), m.group(2) or "", m.group(3), m.group(4)
        if any(w in prefix.lower() for w in _title_block):
            continue
        # Only merge when mid is numeric fragment (split local), not a full local part
        if mid and re.match(r"^[a-z][a-z0-9._%+-]{2,}$", mid, re.I):
            continue
        if mid and not re.match(r"^[0-9][a-z0-9._%+-]{0,20}$", mid, re.I):
            continue
        if " " in prefix.strip():
            continue
        local = f"{prefix}{mid}".replace(" ", "").lower()
        local = re.sub(r"[^a-z0-9._%+-]", "", local)
        domain = f"{host}.{tld}".lower().replace(" ", "")
        if len(local) >= 2 and "." in domain:
            candidate = f"{local}@{domain}"
            if EMAIL_STANDARD_RE.fullmatch(candidate):
                logger.debug("Repaired split email: %s", candidate)
                return candidate

    # Prefer longest valid email (avoids partial locals like "31@gmail.com")
    candidates = []
    for m in EMAIL_STANDARD_RE.finditer(repaired):
        email = m.group(0).lower().strip()
        local, _, domain = email.partition("@")
        if len(local) >= 3 and "." in domain:
            candidates.append((len(local), email))
    if candidates:
        return max(candidates, key=lambda x: x[0])[1]
    return None


def normalize_engineering_term(token: str) -> str:
    """Map engineering/aerospace tokens to recruiter-standard labels."""
    if not token:
        return token
    key = token.strip().lower()
    return ENGINEERING_TERM_MAP.get(key, token.strip())


def is_section_label_token(token: str) -> bool:
    """
    Reject resume category headers parsed as skills.

    "Frontend Development:" → True  (entire string is a label)
    "React" → False
    "Frontend Development: React" → True  (the whole token is a label+value;
        use extract_skills_from_label() to get skills out of it)
    """
    if not token:
        return False
    t = str(token).strip()
    if _SECTION_LABEL_RE.match(t):
        return True
    if ":" in t and len(t) > 15:
        head = t.split(":", 1)[0].strip().lower()
        # Exact compound labels that appear in resume skills sections
        _KNOWN_LABEL_HEADS = {
            "frameworks", "libraries", "tools", "technologies", "skills",
            "programming languages", "programming", "cloud", "databases", "devops",
            "frontend", "backend", "frontend development", "backend development",
            "soft skills", "technical skills", "technical", "languages",
            "core competencies", "core skills", "core concepts",
            "key skills", "concepts",
            # Compound forms like "Databases & Tools", "Languages & Frameworks"
            "databases & tools", "tools & technologies", "languages & frameworks",
            "frameworks & libraries", "tools and platforms", "languages and tools",
            # Aerospace / engineering domain labels
            "simulation", "cad", "design", "aerospace", "mechanical", "propulsion",
            "avionics", "structural", "analysis", "manufacturing", "electrical",
            "core aerospace", "simulation & analysis", "simulation&analysis",
            "simulation and analysis", "cad & design", "cad&design", "cad and design",
            "design & simulation", "design&simulation", "design and simulation",
            "structural analysis", "structural & analysis",
            "analysis & simulation", "analysis&simulation",
        }
        if head in _KNOWN_LABEL_HEADS:
            return True
        # Detect any compound "X & Y" or "X and Y" label heuristically
        if re.match(
            r"^(?:frameworks?|libraries?|tools?|technologies?|databases?|"
            r"languages?|platforms?|concepts?)"
            r"\s+(?:and|&)\s+"
            r"(?:frameworks?|libraries?|tools?|technologies?|databases?|"
            r"languages?|platforms?|concepts?)$",
            head,
            re.I,
        ):
            return True
    return False


def extract_skills_from_label(line: str) -> List[str]:
    """
    Pull skill tokens out of a category-label line instead of discarding it.

    "Frontend Development: React.Js, Vue.js" → ["React.Js", "Vue.js"]
    "Programming Languages: Python, Java, C++" → ["Python", "Java", "C++"]
    "Tools And Platforms: Git, Docker" → ["Git", "Docker"]
    """
    m = _LABEL_COLON_RE.match(line.strip())
    if not m:
        return []
    raw_skills = m.group(1)
    parts = re.split(r"[,;|•·/]+", raw_skills)
    out: List[str] = []
    for p in parts:
        p = p.strip(" .\t")
        if p and len(p) >= 2 and not is_low_quality_token(p):
            out.append(p)
    return out


def is_low_quality_token(token: str) -> bool:
    """Reject malformed fragments before ontology resolution."""
    if not token or not str(token).strip():
        return True
    t = str(token).strip()
    if is_section_label_token(t):
        return True
    if len(t) < 2 and t.upper() not in {"C#", "C++", "R", "GO", "AI", "ML", "CFD", "FEA"}:
        return True
    if t.lower() in _WEAK_ABBREVIATIONS and len(t) <= 4:
        return True
    if _INVALID_FRAGMENT_RE.match(t):
        return True
    if _PARTIAL_OCR_RE.match(t):
        return True
    if t.isdigit() or re.match(r"^(19|20)\d{2}$", t):
        return True
    # Lone punctuation or symbols
    if re.match(r"^[^\w+#./-]+$", t):
        return True
    # Mostly non-alphanumeric skill-like noise
    alnum = sum(c.isalnum() or c in "+#." for c in t)
    if len(t) > 4 and alnum < len(t) * 0.55:
        return True
    return False


def _process_skill_token(token: str, tokens: List[str], from_labels: List[str]) -> None:
    """
    Helper: try token as a label line; if it matches, extend tokens with the
    extracted skills.  Otherwise keep the raw token.
    """
    token = token.strip()
    if not token:
        return
    skills = extract_skills_from_label(token)
    if skills:
        tokens.extend(skills)
        from_labels.extend(skills)
    else:
        tokens.append(token)


def expand_label_lines_to_skills(lines: List[str]) -> Tuple[List[str], List[str]]:
    """
    Convert "Category: skill1, skill2" lines into plain skill tokens.

    Also handles lines where multiple items are joined by separators
    (e.g. "Javascript (Es6+) | Frontend Development: React.Js" → the `|`
    gets collapsed to a space by pdf_normalizer, leaving one long string).

    Strategy:
      1. Try the whole line as a label — if it matches, extract skills.
      2. Otherwise split on common separators (`,`, `|`, `•`, `;`) and
         process each sub-token, which may itself be a label.
      3. Sub-tokens that are not labels are emitted as plain skill candidates.

    Returns (expanded_tokens, extracted_from_labels).
    """
    tokens: List[str] = []
    from_labels: List[str] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Try the whole line as a "Category: ..." label first
        skills = extract_skills_from_label(line)
        if skills:
            tokens.extend(skills)
            from_labels.extend(skills)
            continue
        # Split on separator characters; each part might itself be a label
        parts = re.split(r"[,;|•·]+", line)
        if len(parts) > 1:
            for part in parts:
                _process_skill_token(part, tokens, from_labels)
        else:
            # No separator found — try splitting on consecutive spaces that
            # precede a known category keyword (catches space-collapsed "|" joins)
            category_split = re.split(
                r"\s{2,}(?="
                r"(?:frameworks?|libraries?|tools?|technologies?|skills?|"
                r"databases?|languages?|cloud|devops|concepts?|platforms?|"
                r"core\s|key\s|technical|programming|front[\s-]?end|back[\s-]?end)"
                r")",
                line,
                flags=re.I,
            )
            if len(category_split) > 1:
                for part in category_split:
                    _process_skill_token(part, tokens, from_labels)
            else:
                tokens.append(line)
    return tokens, from_labels


def repair_semantic_tokens(tokens: List[str]) -> Tuple[List[str], List[str]]:
    """
    Normalize engineering terms and drop low-quality tokens.
    Returns (repaired, rejected).
    """
    repaired: List[str] = []
    rejected: List[str] = []
    seen: Set[str] = set()

    for raw in tokens:
        if is_low_quality_token(raw):
            rejected.append(raw)
            continue
        norm = normalize_engineering_term(raw)
        key = norm.lower()
        if key not in seen:
            seen.add(key)
            repaired.append(norm)
    return repaired, rejected


def cleanup_section_block(section_name: str, text: str) -> str:
    """
    Section-aware line cleanup (experience, education, skills, etc.).
    Preserves record boundaries while fixing intra-line PDF noise.
    """
    if not text:
        return ""

    from app.utils.pdf_normalizer import collapse_whitespace_lines, fix_punctuation

    lines: List[str] = []
    for line in text.splitlines():
        ln = fix_punctuation(line)
        ln = re.sub(r"\s+", " ", ln).strip()
        if not ln:
            continue
        # Skills: normalize comma separators
        if section_name == "skills":
            ln = re.sub(r"\s*[,;|•·]\s*", ", ", ln)
        lines.append(ln)

    return collapse_whitespace_lines("\n".join(lines))


# Ontology domain weights — suppress cross-domain false positives
DOMAIN_CATEGORY_BOOST: Dict[str, Set[str]] = {
    "aerospace": {"tools", "engineering", "methodologies"},
    "mechanical": {"tools", "engineering", "methodologies"},
    "software": {"frontend", "backend", "programming_languages", "cloud", "devops", "databases"},
    "electrical": {"tools", "engineering"},
    "general": set(),
}

DOMAIN_CATEGORY_PENALIZE: Dict[str, Set[str]] = {
    "aerospace": {"frontend", "backend", "ai_ml", "cybersecurity"},
    "mechanical": {"frontend", "cybersecurity"},
    "software": set(),
}


def should_allow_ontology_category(
    domain_hint: ResumeDomainHint,
    category: str,
    confidence: float,
    technical_domains: List[str],
) -> bool:
    """
    Domain-sensitive categorization guard.
    e.g. block Frontend for aerospace unless confidence is very high.
    """
    primary = domain_hint.primary
    if primary == "general" or confidence >= 0.95:
        return True

    penalized = DOMAIN_CATEGORY_PENALIZE.get(primary, set())
    if category in penalized and confidence < 0.92:
        return False

    # If skill has explicit technical domain matching resume, allow
    if primary == "aerospace":
        eng_domains = {"engineering", "mechanical", "aerospace", "simulation", "design"}
        if any(d.lower() in eng_domains for d in technical_domains):
            return True
        if category in DOMAIN_CATEGORY_BOOST.get("aerospace", set()):
            return confidence >= 0.85

    boosted = DOMAIN_CATEGORY_BOOST.get(primary, set())
    if category in boosted:
        return True

    if category in penalized:
        return confidence >= 0.95

    return True
