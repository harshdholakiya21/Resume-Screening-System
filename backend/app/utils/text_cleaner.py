"""
Document intelligence preprocessing — orchestrates PDF + entity cleanup.

Pipeline (before ontology / intelligence engine):
  raw parser text
    → pdf_normalizer (spacing, wraps, headers)
    → entity_cleanup (email repair, domain hint, token filters)
    → section reconstruction
    → intelligence engine

Designed for future OCR and multilingual extensions via pluggable stages.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.utils.entity_cleanup import (
    EMAIL_STANDARD_RE,
    ResumeDomainHint,
    detect_resume_domain,
    is_low_quality_token,
    is_section_label_token,
    repair_email,
    repair_semantic_tokens,
)
from app.utils.pdf_normalizer import normalize_pdf_text, remove_cid_artifacts
from app.utils.url_reconstructor import reconstruct_url_fragments

logger = logging.getLogger(__name__)

# Re-export for backward compatibility
from app.utils.pdf_normalizer import fix_pdf_spacing  # noqa: E402, F401


@dataclass
class ReconstructionQuality:
    """
    Quality metrics for the post-extraction reconstruction pass.

    These surface in the recruiter audit panel so reviewers can see how
    confident the parser is in what was extracted.
    """

    email_valid: bool = False
    email_repaired: bool = False
    urls_reconstructed: List[str] = field(default_factory=list)
    cid_artifacts_removed: int = 0
    separator_lines_removed: int = 0
    label_lines_expanded: int = 0
    reconstruction_confidence: float = 0.0  # 0–1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "email_valid": self.email_valid,
            "email_repaired": self.email_repaired,
            "urls_reconstructed": self.urls_reconstructed[:10],
            "cid_artifacts_removed": self.cid_artifacts_removed,
            "separator_lines_removed": self.separator_lines_removed,
            "label_lines_expanded": self.label_lines_expanded,
            "reconstruction_confidence": round(self.reconstruction_confidence, 3),
        }


@dataclass
class PreprocessReport:
    """
    Debug audit trail for recruiter-grade preprocessing.

    Surfaces in ontology_intelligence.preprocessing via to_dict() so the
    frontend Recruiter Audit panel can show exactly what was repaired.
    """

    chars_before: int = 0
    chars_after: int = 0
    domain_hint: Optional[ResumeDomainHint] = None
    repaired_email: Optional[str] = None
    normalization_changes: List[str] = field(default_factory=list)
    rejected_tokens: List[str] = field(default_factory=list)
    text_preview_before: str = ""
    text_preview_after: str = ""
    quality: ReconstructionQuality = field(default_factory=ReconstructionQuality)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chars_before": self.chars_before,
            "chars_after": self.chars_after,
            "domain_primary": self.domain_hint.primary if self.domain_hint else "general",
            "domain_confidence": round(self.domain_hint.confidence, 3) if self.domain_hint else 0,
            "domain_scores": self.domain_hint.scores if self.domain_hint else {},
            "repaired_email": self.repaired_email,
            "normalization_changes": self.normalization_changes[:30],
            "rejected_tokens": self.rejected_tokens[:30],
            "quality": self.quality.to_dict(),
        }


def normalize_encoding(text: str) -> str:
    """Legacy entry — delegates to PDF encoding normalizer."""
    from app.utils.pdf_normalizer import normalize_pdf_encoding

    return normalize_pdf_encoding(text)


def _snapshot_changes(before: str, after: str, report: PreprocessReport, limit: int = 15) -> None:
    """Record line-level diffs for debug logging."""
    b_lines = before.splitlines()
    a_lines = after.splitlines()
    for i, (b, a) in enumerate(zip(b_lines[:limit], a_lines[:limit])):
        if b != a and len(report.normalization_changes) < limit:
            report.normalization_changes.append(f"L{i + 1}: {b[:60]!r} -> {a[:60]!r}")
    if len(b_lines) != len(a_lines):
        report.normalization_changes.append(f"lines {len(b_lines)} -> {len(a_lines)}")


def _looks_like_person_name(line: str) -> bool:
    parts = line.split()
    if not 2 <= len(parts) <= 5:
        return False
    return all(p[0].isupper() and p.isalpha() for p in parts if len(p) > 1)


def _is_contact_or_location_line(line: str) -> bool:
    if "@" in line or "|" in line or re.search(r"\+?\d[\d\s().-]{6,}", line):
        return True
    if re.match(r"^[A-Za-z][A-Za-z\s]{1,40},\s*[A-Za-z][A-Za-z\s]{1,40}$", line.strip()):
        return True
    return False


def _is_section_header_line_preprocess(line: str) -> bool:
    """ALL-CAPS section titles must stay on their own line for section_parser."""
    s = line.strip().rstrip(":").strip()
    if not s or len(s) > 48:
        return False
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return False
    upper_ratio = sum(c.isupper() for c in letters) / len(letters)
    return upper_ratio > 0.85 and len(s.split()) <= 5


def _looks_like_job_title(line: str) -> bool:
    lower = line.lower()
    title_words = (
        "developer", "engineer", "manager", "analyst", "intern", "architect",
        "consultant", "lead", "director", "specialist", "undergraduate", "student",
    )
    return any(w in lower for w in title_words)


def reconstruct_sentences(text: str) -> str:
    """
    Fix broken paragraphs: merge single newlines inside blocks, keep section gaps.
    Avoid merging separate header lines (name vs job title).
    """
    if not text:
        return ""

    blocks = re.split(r"\n\s*\n", text)
    rebuilt: List[str] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        merged: List[str] = []
        buf = lines[0]
        for line in lines[1:]:
            should_merge = False
            if (
                _is_contact_or_location_line(buf)
                or _is_contact_or_location_line(line)
                or _is_section_header_line_preprocess(buf)
                or _is_section_header_line_preprocess(line)
            ):
                should_merge = False
            elif buf and not re.search(r"[.!?:;]$", buf) and line and line[0].islower():
                should_merge = True
            elif (
                buf
                and not re.search(r"[.!?]$", buf)
                and len(buf) < 80
                and not (_looks_like_person_name(buf) and _looks_like_job_title(line))
                and not (_looks_like_job_title(buf) and _looks_like_person_name(line))
                and not (_looks_like_person_name(buf) and _looks_like_person_name(line))
            ):
                # Only merge continuation fragments, not distinct header fields
                if line[0].islower() or (len(line) > 40 and not _looks_like_person_name(line)):
                    should_merge = True

            if should_merge:
                buf = f"{buf} {line}"
            else:
                merged.append(buf)
                buf = line
        merged.append(buf)
        rebuilt.append("\n".join(merged))
    return "\n\n".join(rebuilt)


def _count_cid_artifacts(text: str) -> int:
    """Count (cid:N) placeholders before they are stripped."""
    import re as _re
    return len(_re.findall(r"\(cid:\d+\)", text, _re.I))


def _count_separator_lines(text: str) -> int:
    import re as _re
    return sum(
        1 for ln in text.splitlines()
        if len(ln.strip()) >= 4 and _re.match(r"^[-_=.•*~]{4,}$", ln.strip())
    )


def _compute_reconstruction_confidence(report: PreprocessReport) -> float:
    """
    Heuristic 0–1 confidence that the reconstructed text is high-quality.

    Factors:
      - email extracted and valid   +0.25
      - domain detected             +0.15
      - reasonable char-count change  +0.10
      - no CID artifacts            +0.10
      - no separator spam           +0.05
    """
    score = 0.35  # baseline
    if report.quality.email_valid:
        score += 0.25
    if report.domain_hint and report.domain_hint.primary != "general":
        score += 0.15
    if report.quality.cid_artifacts_removed == 0:
        score += 0.10
    if report.quality.separator_lines_removed == 0:
        score += 0.05
    char_ratio = (
        report.chars_after / report.chars_before
        if report.chars_before > 0
        else 1.0
    )
    if 0.7 <= char_ratio <= 1.05:
        score += 0.10
    return min(1.0, score)


def preprocess_resume_text(
    text: str,
    *,
    log_changes: bool = True,
    preview_chars: int = 600,
) -> tuple[str, PreprocessReport]:
    """
    Production preprocessing entry — call before ResumeIntelligenceEngine.extract().

    Pipeline:
      raw text
        → count CID artifacts + separator lines (quality baseline)
        → normalize_pdf_text (encoding, line wraps, headers, camelCase, separators)
        → reconstruct_sentences (paragraph merging)
        → domain detection
        → email repair + injection
        → header token audit (rejected_tokens)
        → quality metrics computation
    """
    report = PreprocessReport()
    if not text:
        return "", report

    report.chars_before = len(text)
    report.text_preview_before = text[:preview_chars]

    # Quality baseline — count artifacts before stripping
    report.quality.cid_artifacts_removed = _count_cid_artifacts(text)
    report.quality.separator_lines_removed = _count_separator_lines(text)

    if report.quality.cid_artifacts_removed:
        logger.info(
            "Preprocess: removing %d CID artifacts from PDF",
            report.quality.cid_artifacts_removed,
        )

    before = text
    cleaned = normalize_pdf_text(text)
    if cleaned != before:
        report.normalization_changes.append("pdf_normalizer applied")

    # Apply URL fragment reconstruction to the header region of the document
    # so that fragmented LinkedIn/GitHub slugs are fixed in the stored text
    # (not just in the contact parser).  This makes the text preview clean.
    header_end = min(800, len(cleaned))
    header_fixed, url_repairs = reconstruct_url_fragments(cleaned[:header_end])
    if url_repairs:
        cleaned = header_fixed + cleaned[header_end:]
        report.quality.urls_reconstructed = url_repairs
        report.normalization_changes.append(f"urls repaired: {url_repairs}")
        logger.info("URL fragments reconstructed in text: %s", url_repairs)

    cleaned = reconstruct_sentences(cleaned)
    report.domain_hint = detect_resume_domain(cleaned)
    report.repaired_email = repair_email(cleaned)

    if report.repaired_email:
        is_well_formed = bool(EMAIL_STANDARD_RE.fullmatch(report.repaired_email))
        report.quality.email_valid = is_well_formed
        report.quality.email_repaired = report.repaired_email not in cleaned
        report.normalization_changes.append(
            f"email {'repaired' if report.quality.email_repaired else 'found'}: "
            f"{report.repaired_email}"
        )
        cleaned = apply_email_to_text(cleaned, report.repaired_email)
        logger.debug(
            "Email resolved (repaired=%s, valid=%s): %s",
            report.quality.email_repaired,
            is_well_formed,
            report.repaired_email,
        )

    # Header token audit — section labels / OCR fragments filtered before ontology
    for line in cleaned.splitlines()[:25]:
        for part in re.split(r"[,;|•·\s]{2,}|[,;|•·]", line):
            tok = part.strip()
            if tok and (is_low_quality_token(tok) or is_section_label_token(tok)):
                if tok not in report.rejected_tokens:
                    report.rejected_tokens.append(tok)

    report.chars_after = len(cleaned)
    report.text_preview_after = cleaned[:preview_chars]
    _snapshot_changes(before, cleaned, report)

    report.quality.reconstruction_confidence = _compute_reconstruction_confidence(report)

    if log_changes:
        logger.info(
            "Preprocess: %d → %d chars, domain=%s (%.0f%%), "
            "email=%s, cid_artifacts=%d, quality=%.2f, changes=%d",
            report.chars_before,
            report.chars_after,
            report.domain_hint.primary,
            report.domain_hint.confidence * 100,
            report.repaired_email or "—",
            report.quality.cid_artifacts_removed,
            report.quality.reconstruction_confidence,
            len(report.normalization_changes),
        )
        if report.normalization_changes:
            logger.debug("Preprocess changes: %s", report.normalization_changes[:10])

    return cleaned.strip(), report


def clean_resume_text(text: str, preserve_paragraphs: bool = True) -> str:
    """
    Backward-compatible cleaner — runs full preprocess pipeline.
    """
    cleaned, _ = preprocess_resume_text(text, log_changes=False)
    if not preserve_paragraphs:
        cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def build_text_preview(text: str, max_chars: int = 500) -> str:
    if not text:
        return ""
    preview = text[:max_chars]
    if len(text) > max_chars:
        preview = preview.rstrip() + "..."
    return preview


def apply_email_to_text(text: str, email: str) -> str:
    """
    Inject the canonical repaired email into the header region.

    The naive approach (find the broken form via repair_email and replace it)
    fails when repair_email returns the *same* value as email — meaning the
    repaired form equals the canonical form but the fragmented original
    ('harshrajthakor 31@gmail.com') is still in the text.

    This implementation tries every possible split of the local part and
    looks for a space-fragmented version in the first 800 chars.
    """
    if not email or email in text:
        return text

    local, _, domain = email.partition("@")
    if not local or not domain:
        return text

    header = text[:800]

    # Try each split point: "local[:i] <space(s)> local[i:]@domain"
    # Start from split positions that give a meaningful prefix (>= 3 chars)
    for i in range(max(2, len(local) - 10), len(local)):
        prefix = re.escape(local[:i])
        suffix = re.escape(local[i:]) if local[i:] else ""
        domain_pat = re.escape(domain)
        if suffix:
            pat = re.compile(
                rf"{prefix}\s*[\[\(]?\s*{suffix}\s*@\s*{domain_pat}",
                re.I,
            )
        else:
            pat = re.compile(rf"{prefix}\s*@\s*{domain_pat}", re.I)

        m = pat.search(header)
        if m:
            text = text[: m.start()] + email + text[m.start() + len(m.group(0)):]
            logger.debug("Replaced fragmented email %r → %r", m.group(0), email)
            return text

    return text
