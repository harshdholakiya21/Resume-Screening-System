"""
Layout analysis — line-level features for structure-aware segmentation.

Future: OCR bounding boxes, multi-column detection, table regions.
Current: heuristic signals from plain text (PDF/DOCX extracted).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

from app.ai_engine.resume_intelligence.patterns import (
    BULLET_RE,
    DATE_RANGE_RE,
    EMAIL_RE,
    PHONE_RE,
    URL_RE,
)


@dataclass
class LineLayout:
    """Per-line layout features used by section_classifier / segmenter."""

    index: int
    text: str
    indent: int = 0
    is_bullet: bool = False
    is_all_caps_header: bool = False
    has_date_range: bool = False
    has_contact_marker: bool = False
    caps_ratio: float = 0.0
    word_count: int = 0

    def to_dict(self) -> dict:
        return {
            "line": self.index,
            "indent": self.indent,
            "bullet": self.is_bullet,
            "caps_header": self.is_all_caps_header,
            "contact": self.has_contact_marker,
        }


@dataclass
class LayoutReport:
    lines: List[LineLayout] = field(default_factory=list)
    likely_multi_column: bool = False
    avg_line_length: float = 0.0

    def to_hints(self) -> dict:
        return {
            "line_count": len(self.lines),
            "likely_multi_column": self.likely_multi_column,
            "avg_line_length": round(self.avg_line_length, 1),
        }


def _caps_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(c.isupper() for c in letters) / len(letters)


def _is_all_caps_header(line: str) -> bool:
    s = line.strip().rstrip(":").strip()
    if not s or len(s) > 52:
        return False
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return False
    return sum(c.isupper() for c in letters) / len(letters) > 0.82 and len(s.split()) <= 6


def analyze_layout(lines: List[str]) -> LayoutReport:
    """Build layout features for each non-empty line."""
    report = LayoutReport()
    lengths: List[int] = []

    for i, raw in enumerate(lines):
        text = raw.strip()
        if not text:
            continue
        indent = len(raw) - len(raw.lstrip())
        ll = LineLayout(
            index=i,
            text=text,
            indent=indent,
            is_bullet=bool(BULLET_RE.match(text) or text.startswith("- ")),
            is_all_caps_header=_is_all_caps_header(text),
            has_date_range=bool(DATE_RANGE_RE.search(text)),
            has_contact_marker=bool(
                EMAIL_RE.search(text)
                or PHONE_RE.search(text)
                or URL_RE.search(text)
                or "@" in text
                or "|" in text
            ),
            caps_ratio=_caps_ratio(text),
            word_count=len(text.split()),
        )
        report.lines.append(ll)
        lengths.append(len(text))

    if lengths:
        report.avg_line_length = sum(lengths) / len(lengths)
        # Heuristic: many short lines + high indent variance → possible columns
        short = sum(1 for L in lengths if L < 35)
        report.likely_multi_column = short > len(lengths) * 0.45 and len(lengths) > 20

    return report
