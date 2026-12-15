"""
URL reconstruction — repair fragmented links produced by PDF text extraction.

PDF extractors often insert spaces inside URLs when the font kerning/spacing
information is incorrect or when a URL wraps across a line.  This module
repairs the two most common patterns:

  1. Intra-token spaces:
       linkedin.com/in/yuvraj-gohil-ab 55922 a 7
       → linkedin.com/in/yuvraj-gohil-ab55922a7

  2. Line-break splits (handled upstream by fix_line_wraps; kept here for
       safety on raw contact-block lines):
       github.com/alex
       kumar-dev
       → github.com/alexkumar-dev

Architecture notes (future readiness):
  - All repairs are plain-string operations — OCR output goes through the same
    path unchanged.
  - Embeddings / semantic search will consume the *reconstructed* URLs, not
    the fragmented originals, so no downstream changes are needed.
"""

from __future__ import annotations

import logging
import re
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

# ── known URL prefixes that identify a "live" URL fragment ──────────────────
_URL_HOST_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("linkedin",  re.compile(r"linkedin\.com/in/", re.I)),
    ("github",    re.compile(r"github\.com/", re.I)),
    ("leetcode",  re.compile(r"leetcode\.com/u?/", re.I)),
    ("portfolio", re.compile(r"https?://", re.I)),
]

# Characters valid inside a URL path (everything except whitespace and control)
_URL_VALID_CHARS = re.compile(r"[^\s\x00-\x1f\x7f]")

# Detects a string that looks like a URL slug fragment (alphanumeric + URL-safe)
# Excludes tokens that contain a new domain pattern (word.tld) to prevent one
# URL from being absorbed into another (e.g. "leetcode.com/u/…" eaten by LinkedIn).
_SLUG_FRAGMENT_RE = re.compile(r"^[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%\-]+$")

# Pattern that identifies the start of a NEW URL (new domain) — stops absorption
_NEW_DOMAIN_RE = re.compile(
    r"[a-z]{2,20}\.(com|in|io|net|org|dev|co|edu|gov|me)\b",
    re.I,
)

# Maximum gap (in chars) between the base URL and continuation fragments
_MAX_FRAGMENT_LOOK_AHEAD = 120


def _is_url_fragment(token: str) -> bool:
    """
    True if token looks like a URL slug fragment (no whitespace, valid chars).

    Single-char fragments are allowed because alphanumeric IDs (e.g. the "a7"
    in "ab55922a7") can produce single-letter tokens after space-splitting.
    """
    t = token.strip()
    return bool(t) and bool(_SLUG_FRAGMENT_RE.match(t)) and len(t) >= 1


def reconstruct_url_fragments(text: str) -> Tuple[str, List[str]]:
    """
    Scan *text* (typically a header/contact block) and collapse space-fragmented
    URLs back into single tokens.

    Returns (repaired_text, list_of_repairs_made).

    Example:
      "linkedin.com/in/yuvraj-gohil-ab 55922 a 7"
      → "linkedin.com/in/yuvraj-gohil-ab55922a7"
    """
    repairs: List[str] = []

    for prefix_name, prefix_re in _URL_HOST_PATTERNS:
        m = prefix_re.search(text)
        if not m:
            continue

        # Position just before the host start (include https:// if present)
        url_start = max(0, m.start() - 8)
        # Scan forward from the match to collect the URL up to the point where
        # only whitespace tokens remain
        raw_tail = text[m.start():]

        # Split on whitespace; greedily absorb tokens that look like slug parts
        tokens = re.split(r"\s+", raw_tail.strip())
        if len(tokens) <= 1:
            # Nothing to merge
            continue

        base = tokens[0]
        to_merge: List[str] = []
        stopped_at = 1

        for j in range(1, min(len(tokens), 12)):
            tok = tokens[j]
            if not tok:
                break
            # Stop if this token looks like the beginning of a NEW URL (new domain).
            # This prevents "linkedin.com/…slug…" from absorbing "leetcode.com/u/…"
            # when both appear on the same line separated by only spaces.
            if j > 0 and _NEW_DOMAIN_RE.search(tok):
                break
            if not _is_url_fragment(tok):
                break
            # Short alpha tokens (single letter) are valid in alphanumeric profile IDs.
            # e.g. "yuvraj-gohil-ab 55922 a 7" → the "a" and "7" are part of the slug.
            to_merge.append(tok)
            stopped_at = j + 1

        if to_merge:
            original_fragment = raw_tail[:_MAX_FRAGMENT_LOOK_AHEAD]
            repaired_url = base + "".join(to_merge)
            repaired_tail = repaired_url + (
                " " + " ".join(tokens[stopped_at:]) if tokens[stopped_at:] else ""
            )
            repaired_text_fragment = raw_tail.replace(
                " ".join(tokens[:stopped_at]), repaired_url, 1
            )
            text = text[: m.start()] + repaired_text_fragment
            repairs.append(
                f"{prefix_name}: {base}{''.join(['...'[:3]])} → {repaired_url}"
            )
            logger.debug(
                "URL reconstructed (%s): %r → %r",
                prefix_name,
                " ".join(tokens[:stopped_at]),
                repaired_url,
            )

    return text, repairs


def repair_fragmented_urls_in_block(lines: List[str]) -> Tuple[List[str], List[str]]:
    """
    Apply URL reconstruction to a list of header/contact lines.

    Lines with fragmented URLs (e.g. linkedin slug split across spaces) are
    repaired in-place.  Returns (repaired_lines, list_of_repairs).
    """
    all_repairs: List[str] = []
    repaired: List[str] = []
    for line in lines:
        fixed, reps = reconstruct_url_fragments(line)
        repaired.append(fixed)
        all_repairs.extend(reps)
    return repaired, all_repairs


def extract_clean_linkedin(text: str) -> Optional[str]:
    """Return reconstructed LinkedIn URL from text, or None."""
    fixed, _ = reconstruct_url_fragments(text)
    m = re.search(
        r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-./]+",
        fixed,
        re.I,
    )
    return m.group(0).strip() if m else None


def extract_clean_github(text: str) -> Optional[str]:
    """Return reconstructed GitHub URL from text, or None."""
    fixed, _ = reconstruct_url_fragments(text)
    m = re.search(
        r"(?:https?://)?(?:www\.)?github\.com/[\w\-./]+",
        fixed,
        re.I,
    )
    return m.group(0).strip() if m else None


def extract_clean_leetcode(text: str) -> Optional[str]:
    """Return reconstructed LeetCode URL from text, or None."""
    fixed, _ = reconstruct_url_fragments(text)
    m = re.search(
        r"(?:https?://)?(?:www\.)?leetcode\.com/u?/[\w\-./]+",
        fixed,
        re.I,
    )
    return m.group(0).strip() if m else None
