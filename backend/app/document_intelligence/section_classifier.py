"""
Section classification — map lines/headers to document regions with confidence.

Works with layout_analyzer features and regex section patterns (legacy compatible).
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

from app.ai_engine.resume_intelligence.section_parser import is_section_header
from app.document_intelligence.layout_analyzer import LineLayout

# Inline category labels inside skills (not real sections)
_SKILLS_SUBLABEL_RE = re.compile(
    r"^(?:programming\s+languages?|frontend\s+development|backend\s+development|"
    r"tools?\s+and\s+platforms?|frameworks?\s*(?:&|and)\s*libraries?|"
    r"databases?|cloud|devops|methodolog(?:y|ies))\s*:?\s*$",
    re.I,
)

# Domain-sensitive section aliases (aerospace/mechanical often use different headers)
_DOMAIN_SECTION_ALIASES: dict[str, dict[str, str]] = {
    "aerospace": {
        "technical expertise": "skills",
        "design tools": "skills",
        "simulation": "skills",
    },
    "mechanical": {
        "technical skills": "skills",
        "design software": "skills",
    },
    "software": {},
}


def classify_line(
    line: str,
    layout: Optional[LineLayout] = None,
    domain_primary: str = "general",
) -> Tuple[Optional[str], float, str]:
    """
    Return (section_key, confidence, reason) for a candidate header line.
    """
    clean = line.strip().rstrip(":").strip()
    if not clean:
        return None, 0.0, "empty"

    if _SKILLS_SUBLABEL_RE.match(clean):
        return None, 0.0, "skills_sublabel_not_section"

    key = is_section_header(line)
    if key:
        conf = 0.92
        if layout and layout.is_all_caps_header:
            conf = min(0.98, conf + 0.04)
        return key, conf, "regex_section_header"

    lower = clean.lower()
    aliases = _DOMAIN_SECTION_ALIASES.get(domain_primary, {})
    if lower in aliases:
        return aliases[lower], 0.85, f"domain_alias_{domain_primary}"

    # Soft header: short ALL CAPS without colon
    if layout and layout.is_all_caps_header and layout.word_count <= 4:
        return None, 0.0, "ambiguous_caps"

    return None, 0.0, "not_section"
