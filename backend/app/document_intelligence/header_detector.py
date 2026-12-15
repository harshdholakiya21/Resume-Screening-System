"""
Header & contact block detection — isolate candidate identity from body content.

Prevents contact lines from leaking into experience/project parsers.
Applies URL fragment reconstruction before entity extraction so that
fragmented LinkedIn/GitHub slugs (e.g. "linkedin.com/in/alex-k 123 b 7")
are reunified before pattern matching.
"""

from __future__ import annotations

import logging
import re
from typing import List, Optional, Tuple

from app.ai_engine.resume_intelligence.patterns import (
    EMAIL_RE,
    NAME_STOPWORDS,
    PHONE_RE,
    ROLE_KEYWORDS,
    URL_RE,
)
from app.document_intelligence.types import ContactInfo, HeaderBlock
from app.utils.entity_cleanup import repair_email
from app.utils.url_reconstructor import (
    extract_clean_github,
    extract_clean_leetcode,
    extract_clean_linkedin,
    repair_fragmented_urls_in_block,
)

logger = logging.getLogger(__name__)

PORTFOLIO_SKIP = ("linkedin.com", "github.com", "leetcode.com", "mailto:")

# Lines that must never become experience/project blocks
CONTACT_LINE_RE = re.compile(
    r"(@|linkedin\.com|github\.com|leetcode\.com|hackerrank|codechef|"
    r"\+?\d[\d\s().-]{8,}\d|mailto:|\|\s*\d)",
    re.I,
)


def is_contact_line(line: str) -> bool:
    """True if line is clearly contact/header metadata."""
    if not line or not line.strip():
        return False
    s = line.strip()
    if CONTACT_LINE_RE.search(s):
        return True
    if EMAIL_RE.search(s) and len(s) < 120:
        return True
    if PHONE_RE.search(s) and len(s.split()) <= 12:
        return True
    return False


def is_likely_experience_block_header(lines: List[str]) -> bool:
    """Experience blocks should have role/company/date — not pure contact."""
    if not lines:
        return False
    joined = " ".join(lines[:3]).lower()
    if is_contact_line(lines[0]) and len(lines) == 1:
        return False
    if all(is_contact_line(ln) for ln in lines[:2]):
        return False
    if any(kw in joined for kw in ROLE_KEYWORDS):
        return True
    from app.ai_engine.resume_intelligence.patterns import DATE_RANGE_RE

    return bool(DATE_RANGE_RE.search(joined))


def detect_header_block(
    lines: List[str],
    first_section_line: int,
) -> HeaderBlock:
    """
    Lines before first major section belong to header/identity block.
    """
    end = max(0, min(first_section_line, len(lines)))
    header_lines = [ln.strip() for ln in lines[:end] if ln.strip()]
    conf = 0.75
    if header_lines and is_contact_line(header_lines[0]):
        conf = 0.7
    if any(is_contact_line(l) for l in header_lines):
        conf = min(0.95, conf + 0.12)
    return HeaderBlock(
        lines=header_lines,
        start_line=0,
        end_line=end,
        confidence=conf,
    )


def parse_contact_block(header_lines: List[str], full_text: str) -> ContactInfo:
    """
    Extract contact entities from the header/identity block.

    Pipeline:
      1. Reconstruct fragmented URLs (PDF spaces inside LinkedIn/GitHub slugs)
      2. Prefer well-formed email; fall back to repair_email for split locals
      3. Phone extraction with digit-count guard
      4. LinkedIn / GitHub / LeetCode via URL reconstructor helpers
      5. Portfolio: first non-platform URL
      6. Name / headline / location from remaining header lines
    """
    # Step 1: URL fragment reconstruction on raw header lines
    if header_lines:
        repaired_lines, url_repairs = repair_fragmented_urls_in_block(header_lines)
        if url_repairs:
            logger.info("URL fragments reconstructed: %s", url_repairs)
    else:
        repaired_lines = []

    text = "\n".join(repaired_lines) if repaired_lines else full_text[:2000]

    # Step 2: email
    # Always run both paths; prefer repaired result when the direct regex match
    # has a suspiciously short or all-digit local part (e.g. "31@gmail.com"
    # when the real address is "harshrajthakor31@gmail.com").
    email_direct = _first(EMAIL_RE, text)
    email_repaired = repair_email(text)
    email = _pick_best_email(email_direct, email_repaired)

    # Step 3: phone
    phone = None
    for m in PHONE_RE.finditer(text):
        raw = m.group(0).strip()
        digits = re.sub(r"\D", "", raw)
        if 10 <= len(digits) <= 15:
            phone = raw
            break

    # Step 4: platform URLs (use reconstructor to handle fragmented slugs)
    linkedin = extract_clean_linkedin(text)
    github = extract_clean_github(text)
    leetcode = extract_clean_leetcode(text)

    # Step 5: portfolio — first URL that is not a known platform
    portfolio = None
    for m in URL_RE.finditer(text):
        u = m.group(0)
        low = u.lower()
        if any(s in low for s in PORTFOLIO_SKIP):
            continue
        portfolio = u
        break

    # Step 6: name / headline / location — use repaired lines
    name = _extract_name(repaired_lines or header_lines, email)
    headline = _extract_headline(repaired_lines or header_lines, name)
    location = _extract_location(repaired_lines or header_lines)

    if email:
        logger.debug("Contact email resolved: %s", email)
    if linkedin:
        logger.debug("LinkedIn resolved: %s", linkedin)
    if github:
        logger.debug("GitHub resolved: %s", github)

    return ContactInfo(
        email=email.lower() if email else None,
        phone=phone,
        linkedin=linkedin,
        github=github,
        leetcode=leetcode,
        portfolio=portfolio,
        location=location,
        full_name=name,
        headline=headline,
    )


def _first(pattern: re.Pattern[str], text: str) -> Optional[str]:
    m = pattern.search(text)
    return m.group(0).strip() if m else None


def _pick_best_email(direct: Optional[str], repaired: Optional[str]) -> Optional[str]:
    """
    Choose the higher-quality email from two candidates.

    Criteria (in order):
      1. If only one is available, use it.
      2. If the direct regex match has a local part that is all-digits or very
         short (< 4 chars), it is almost certainly a fragment — prefer repaired.
         Example: "31@gmail.com" vs "harshrajthakor31@gmail.com"
      3. Prefer the candidate with the longer local part (more complete address).
    """
    if not direct and not repaired:
        return None
    if not repaired:
        return direct
    if not direct:
        return repaired

    local_d = direct.split("@")[0]
    local_r = repaired.split("@")[0]

    # If the direct match is a short numeric fragment, prefer the repaired version
    if len(local_d) < 4 or local_d.isdigit():
        if len(local_r) > len(local_d):
            logger.debug(
                "Preferring repaired email %r over short/numeric direct match %r",
                repaired,
                direct,
            )
            return repaired

    # Prefer the longer local part in general
    if len(local_r) > len(local_d):
        return repaired
    return direct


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
        if is_contact_line(line):
            continue
        if len(line) > 70:
            continue
        words = line.split()
        if 2 <= len(words) <= 5 and sum(w[0].isupper() for w in words if w) >= len(words) - 1:
            return _clean_name(line)
    if email:
        local = email.split("@")[0].replace(".", " ").replace("_", " ")
        parts = local.split()
        if 2 <= len(parts) <= 4 and not parts[0].isdigit():
            return " ".join(p.capitalize() for p in parts)
    return None


def _clean_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).title()


def _extract_headline(header_lines: List[str], name: Optional[str]) -> Optional[str]:
    for line in header_lines[1:10]:
        if name and line.lower() == name.lower():
            continue
        if is_contact_line(line):
            continue
        if any(kw in line.lower() for kw in ROLE_KEYWORDS):
            return line.strip()
    return None


def _extract_location(header_lines: List[str]) -> Optional[str]:
    loc_re = re.compile(
        r"^[A-Z][a-zA-Z\s,.-]+,\s*[A-Z]{2,}(?:\s+\d{5})?$|"
        r"^[A-Z][a-zA-Z\s,.-]+,\s*[A-Z][a-zA-Z\s]+$",
    )
    for line in header_lines[1:10]:
        if is_contact_line(line):
            continue
        normalized = re.sub(r",\s*", ", ", line.strip())
        if loc_re.match(normalized) and len(normalized) < 80:
            return normalized
    return None


def strip_contact_lines_from_section(section_text: str) -> Tuple[str, List[str]]:
    """Remove contact/header lines mistakenly inside experience/projects."""
    if not section_text:
        return "", []
    kept: List[str] = []
    removed: List[str] = []
    for line in section_text.splitlines():
        ln = line.strip()
        if not ln:
            kept.append(line)
            continue
        if is_contact_line(ln) and not is_likely_experience_block_header([ln]):
            removed.append(ln)
            logger.debug("Stripped contact line from section: %s", ln[:60])
            continue
        kept.append(line)
    return "\n".join(kept).strip(), removed
