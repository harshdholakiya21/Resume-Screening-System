"""
PDF-specific text normalization — runs before general NLP cleanup.

Handles extraction artifacts from pdfplumber/PyMuPDF:
  - glued section headers and camelCase words
  - hyphenated line wraps
  - collapsed/missing whitespace
  - punctuation glued to tokens
  - CID font-encoding garbage: (cid:127), (cid:58), etc.
  - invisible/ambiguous unicode separators and dashes
  - fragmented URLs split across lines or with embedded spaces

Future: OCR pass produces text with similar artifacts — this normalizer
  applies identically to OCR output since it works on plain strings.
"""

from __future__ import annotations

import re
import unicodedata

# PDF font-encoding artifacts: (cid:127), (cid:58), (cid:61) …
_CID_ARTIFACT_RE = re.compile(r"\(cid:\d+\)", re.I)

# Invisible/ambiguous unicode code-points that appear in PDF extracts
_UNICODE_SEPARATOR_MAP = str.maketrans({
    "\u00a0": " ",   # non-breaking space
    "\u200b": "",    # zero-width space
    "\u200c": "",    # zero-width non-joiner
    "\u200d": "",    # zero-width joiner
    "\u2028": "\n",  # line separator
    "\u2029": "\n",  # paragraph separator
    "\ufeff": "",    # BOM / zero-width no-break space
    "\u00ad": "",    # soft hyphen (PDF sometimes inserts these mid-word)
    "\u2013": "-",   # en-dash → hyphen (keeps date ranges intact)
    "\u2014": " - ", # em-dash → spaced hyphen
    "\u2022": "•",   # bullet normalization
    "\u25cf": "•",   # filled circle bullet
    "\u25e6": "•",   # white bullet
    "\u2043": "•",   # hyphen bullet
})

# Known ALL-CAPS glued resume headers (order: longer → shorter to avoid partial matches).
# ONLY include genuinely-glued multi-word patterns; single-word entries are excluded
# because they match sub-strings of normal words when IGNORECASE is used
# (e.g. "EXPERIENCE" with IGNORECASE would corrupt "experienced" → "EXPERIENCEd").
_GLUED_HEADERS: list[tuple[str, str]] = [
    (r"PROFESSIONALSUMMARY",        "PROFESSIONAL SUMMARY"),
    (r"PROFESSIONALEXPERIENCE",     "PROFESSIONAL EXPERIENCE"),
    (r"WORKEXPERIENCE",             "WORK EXPERIENCE"),
    (r"TECHNICALSKILLS",            "TECHNICAL SKILLS"),
    (r"CORECOMPETENCIES",           "CORE COMPETENCIES"),
    (r"EDUCATIONALQUALIFICATION",   "EDUCATIONAL QUALIFICATION"),
    (r"EDUCATIONALBACKGROUND",      "EDUCATIONAL BACKGROUND"),
    (r"ACADEMICPROJECTS",           "ACADEMIC PROJECTS"),
    (r"ACADEMICPROJECT",            "ACADEMIC PROJECT"),
    (r"PERSONALPROJECTS",           "PERSONAL PROJECTS"),
    (r"CERTIFICATIONSAND",          "CERTIFICATIONS AND"),
    (r"KEYACHIEVEMENTS",            "KEY ACHIEVEMENTS"),
    (r"INTERNSHIPEXPERIENCE",       "INTERNSHIP EXPERIENCE"),
    # Single-word patterns intentionally removed: INTERNSHIP, ACHIEVEMENTS,
    # CERTIFICATIONS, EXPERIENCE, EDUCATION, PROJECTS, SUMMARY, SKILLS.
    # These are no-ops (map to themselves) and with re.IGNORECASE they corrupt
    # normal prose: "experienced" → "EXPERIENCEd", "internship" → "INTERNSHIP".
]

# Word boundary repair: common resume compounds split by PDF.
# Pattern: (regex, replacement) — applied with re.IGNORECASE.
_COMPOUND_REPAIRS: list[tuple[str, str]] = [
    # Engineering / STEM subject compounds
    (r"\bFiniteElement\b",              "Finite Element"),
    (r"\bfiniteelement\b",              "finite element"),
    (r"\bAeronauticalEngineering\b",    "Aeronautical Engineering"),
    (r"\bComputerScience\b",            "Computer Science"),
    (r"\bMachineLearning\b",            "Machine Learning"),
    (r"\bDataScience\b",                "Data Science"),
    (r"\bFlightMechanics\b",            "Flight Mechanics"),
    (r"\bStructuralAnalysis\b",         "Structural Analysis"),
    (r"\bComputationalFluid\b",         "Computational Fluid"),
    (r"\bFluidDynamics\b",              "Fluid Dynamics"),
    (r"\bSoftwareEngineering\b",        "Software Engineering"),
    (r"\bElectricalEngineering\b",      "Electrical Engineering"),
    (r"\bMechanicalEngineering\b",      "Mechanical Engineering"),
    (r"\bCivilEngineering\b",           "Civil Engineering"),
    (r"\bInformationTechnology\b",      "Information Technology"),
    (r"\bArtificialIntelligence\b",     "Artificial Intelligence"),
    (r"\belementmodeling\b",            "element modeling"),
    (r"\bhandson\b",                    "hands-on"),
    (r"\bhandsonexperience\b",          "hands-on experience"),
    # Glued academic/career descriptors: "Engineeringundergraduate"
    # General rule: insert space before known suffix words that follow a letter directly
    (r"(?<=[a-z])(undergraduate|postgraduate|graduate|student|internship|fresher)", r" \1"),
    # Glued program names: "B.Techundergraduate", "M.Techstudent"
    (r"(?<=[A-Za-z]\.)(undergraduate|postgraduate|graduate|student)", r" \1"),
    # "engineeringundergraduate" → "engineering undergraduate" (already handled above but belt+braces)
    (r"\bengineering(undergraduate|student|graduate|degree|program)\b",    r"engineering \1"),
    (r"\btechnology(undergraduate|student|graduate|degree|program)\b",     r"technology \1"),
    (r"\bscience(undergraduate|student|graduate|degree|program)\b",        r"science \1"),
]

# Brand names / proper nouns that must be re-merged after camelCase splitting.
# camelCase splitter turns "GitHub" → "Git Hub", "n8n" → "n 8 n", etc.
# These post-fix repairs restore canonical capitalisation.
_BRAND_NAME_FIXES: list[tuple[str, str]] = [
    (r"\bGit\s+Hub\b",         "GitHub"),
    (r"\bLinked\s+In\b",       "LinkedIn"),
    (r"\bType\s+Script\b",     "TypeScript"),
    (r"\bJava\s+Script\b",     "JavaScript"),
    (r"\bNode\s+Js\b",         "Node.js"),
    (r"\bReact\s+Js\b",        "React.js"),
    (r"\bVue\s+Js\b",          "Vue.js"),
    (r"\bNext\s+Js\b",         "Next.js"),
    (r"\bMongo\s+Db\b",        "MongoDB"),
    (r"\bPost\s+Gre\s+Sql\b",  "PostgreSQL"),
    (r"\bPost\s+Gre\b",        "Postgre"),   # partial; full handled above
    (r"\bMy\s+Sql\b",          "MySQL"),
    (r"\bDynam\s+Odb\b",       "DynamoDB"),
    (r"\bAuto\s+Cad\b",        "AutoCAD"),
    (r"\bSolid\s+Works\b",     "SolidWorks"),
    (r"\bCatia\s+V\s+5\b",     "CATIA V5"),
    (r"\bAns\s+Ys\b",          "ANSYS"),
    (r"\bIntel\s+Lij\b",       "IntelliJ"),
    (r"\bVs\s+Code\b",         "VS Code"),
    # digit-letter brand names that get split by digit-boundary rules
    (r"\bn\s+8\s+n\b",         "n8n"),       # workflow automation tool
    (r"\bEs\s+6\b",            "ES6"),
    (r"\bEs\s+5\b",            "ES5"),
    (r"\bEs\s+2015\b",         "ES2015"),
    (r"\bReact\s+18\b",        "React 18"),   # keep space here — version tag
    (r"\bNode\s+18\b",         "Node 18"),
]

# Punctuation artifacts from PDF extractors
_PUNCT_FIXES = [
    (r"\s*,\s*,", ","),
    (r"\s*\.\s*\.", "."),
    (r"\(\s+", "("),
    (r"\s+\)", ")"),
    (r"\|\s*\|", "|"),
    (r"•\s*•", "•"),
]

# Hyphenated line-wrap: "structural-\nanalysis" -> "structuralanalysis" then we space camelCase
_HYPHEN_WRAP_RE = re.compile(r"(\w+)-\s*\n\s*(\w+)", re.MULTILINE)
_SOFT_WRAP_RE = re.compile(r"(?<=[a-z,;])\n(?=[a-z])", re.MULTILINE)


def remove_cid_artifacts(text: str) -> str:
    """
    Strip CID font-encoding garbage inserted by pdfplumber/PyMuPDF.

    (cid:127) appears when PDF uses a non-standard encoding map and the
    extractor cannot resolve the glyph — it emits (cid:N) as a placeholder.
    """
    return _CID_ARTIFACT_RE.sub("", text)


def normalize_pdf_encoding(text: str) -> str:
    """
    Encoding normalization pass — must run before all other fixers.

    Order matters:
      1. CID artifacts (garbage glyphs from non-standard PDF fonts)
      2. Unicode separator map (NBSP, zero-width, soft-hyphen, em/en-dash)
      3. NFKC normalization (ligatures, fullwidth chars, etc.)
      4. Strip remaining C-category control chars (keep newlines/tabs)
    """
    if not text:
        return ""
    text = remove_cid_artifacts(text)
    text = text.replace("\x00", "")
    text = text.translate(_UNICODE_SEPARATOR_MAP)
    text = unicodedata.normalize("NFKC", text)
    text = "".join(
        ch for ch in text
        if ch in "\n\t\r" or not unicodedata.category(ch).startswith("C")
    )
    return text


def fix_glued_headers(text: str) -> str:
    for pattern, replacement in _GLUED_HEADERS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def fix_compound_words(text: str) -> str:
    for pattern, replacement in _COMPOUND_REPAIRS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def fix_brand_names(text: str) -> str:
    """
    Restore brand-name capitalisation after camelCase / digit splitting.

    camelCase splitting turns "GitHub" → "Git Hub" and "n8n" → "n 8 n".
    This pass re-merges those known tokens to their canonical forms.
    """
    for pattern, replacement in _BRAND_NAME_FIXES:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def fix_camelcase_splits(text: str) -> str:
    """
    Insert space at camelCase boundaries, then restore brand names.

    Handles:
      - lower→upper boundary:  AeronauticalEngineering → Aeronautical Engineering
      - letter→digit boundary: CATIAV5 → CATIA V5
      - digit→letter boundary: V5Analysis → V5 Analysis

    Brand names (GitHub, LinkedIn, TypeScript, n8n …) are restored by
    fix_brand_names() after the aggressive splitting pass.
    """
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    # Digit boundaries: CATIAV5 -> CATIA V5
    text = re.sub(r"([A-Za-z])(\d)", r"\1 \2", text)
    text = re.sub(r"(\d)([A-Za-z])", r"\1 \2", text)
    # Restore known brand names that the above splits broke
    text = fix_brand_names(text)
    return text


def fix_merged_words(text: str) -> str:
    """
    Repair glued lowercase words from collapsed PDF spaces.

    undergraduateAeronautical -> undergraduate Aeronautical
    """
    text = re.sub(
        r"\b([a-z]{4,})([A-Z][a-z]{3,})\b",
        r"\1 \2",
        text,
    )
    text = re.sub(
        r"\b([a-z]{6,})(undergraduate|engineering|experience|analysis)\b",
        r"\1 \2",
        text,
        flags=re.I,
    )
    return text


def fix_line_wraps(text: str) -> str:
    """Rejoin lines broken mid-word or mid-sentence by PDF column layout."""
    text = _HYPHEN_WRAP_RE.sub(r"\1\2", text)
    # Soft-wrap join line-by-line — never glue name row onto email/contact row
    lines = text.split("\n")
    merged_lines: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if i + 1 < len(lines):
            nxt = lines[i + 1].strip()
            if (
                nxt
                and "@" not in nxt
                and "|" not in nxt
                and "@" not in line
                and line
                and not re.search(r"[.!?:;]$", line.rstrip())
                and nxt[0].islower()
            ):
                line = f"{line.rstrip()} {nxt}"
                i += 2
                merged_lines.append(line)
                continue
        merged_lines.append(line)
        i += 1
    return "\n".join(merged_lines)


def fix_punctuation(text: str) -> str:
    for pattern, repl in _PUNCT_FIXES:
        text = re.sub(pattern, repl, text)
    # Comma glued to word: Vadodara,Gujarat -> Vadodara, Gujarat
    text = re.sub(r",([A-Za-z])", r", \1", text)
    # Colon glued to word at start of skill label lines: "Python:3.9" → "Python: 3.9"
    text = re.sub(r"([A-Za-z])(\:)([A-Za-z])", r"\1: \3", text)
    return text


def fix_separator_lines(text: str) -> str:
    """
    Remove pure-separator lines that PDF extractors emit as visual dividers.

    Lines consisting only of dashes, underscores, equals signs, or dots
    (typical PDF section separators) add no semantic content and break
    section boundary detection.
    """
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        # Pure separator: at least 4 chars, all from separator set
        if len(stripped) >= 4 and re.match(r"^[-_=.•*~]{4,}$", stripped):
            continue
        lines.append(line)
    return "\n".join(lines)


def collapse_whitespace_lines(text: str) -> str:
    lines = []
    for line in text.splitlines():
        ln = re.sub(r"[ \t]+", " ", line).strip()
        lines.append(ln)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def normalize_pdf_text(text: str) -> str:
    """
    Full PDF normalization pipeline (no section logic).
    Safe to call on raw parser output before any entity extraction.

    Stage order is intentional:
      1. encoding  — remove garbage before any regex sees it
      2. line_wraps — rejoin mid-word breaks before header detection
      3. glued_headers — split ALLCAPSSECTIONS before camelCase pass
      4. compound_words — explicit multi-word repairs
      5. merged_words — lowercase+uppercase boundary splits
      6. camelcase — general lower→upper boundary splits
      7. separator_lines — remove visual dividers (---, ===)
      8. punctuation — comma/colon spacing
      9. whitespace — final collapse
    """
    if not text:
        return ""
    text = normalize_pdf_encoding(text)
    text = fix_line_wraps(text)
    text = fix_glued_headers(text)
    text = fix_compound_words(text)
    text = fix_merged_words(text)
    text = fix_camelcase_splits(text)
    text = fix_separator_lines(text)
    text = fix_punctuation(text)
    text = collapse_whitespace_lines(text)
    return text


# Backward-compatible alias used by tests and legacy imports
def fix_pdf_spacing(text: str) -> str:
    return normalize_pdf_text(text)
