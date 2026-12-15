"""
Job Description Intelligence — structured extraction from raw JD text.

Pipeline:
  Raw JD text
  → section detection (required / preferred / responsibilities / education / certs)
  → ontology skill normalization (reuses resume ontology engine)
  → implied skill inference (domain-aware, conservative)
  → structured JobIntelligenceResult

This mirrors the resume extraction pipeline but is optimised for JD language:
  "Must have", "Required", "Preferred", "Nice to have", "Responsibilities"
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from app.ontology.service import OntologyService, is_ontology_ready
from app.utils.entity_cleanup import (
    ENGINEERING_TERM_MAP,
    ResumeDomainHint,
    detect_resume_domain,
    is_low_quality_token,
    normalize_engineering_term,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Section-boundary patterns for JD text
# ---------------------------------------------------------------------------
_REQUIRED_RE = re.compile(
    r"(?:^|\n)\s*(?:required|must\s+have|mandatory|essential|minimum\s+qualifications?|"
    r"basic\s+qualifications?|key\s+requirements?)\s*[:\-]?\s*\n",
    re.I | re.MULTILINE,
)
_PREFERRED_RE = re.compile(
    r"(?:^|\n)\s*(?:preferred|nice\s+to\s+have|good\s+to\s+have|bonus|plus|"
    r"desired|preferred\s+qualifications?|additional)\s*[:\-]?\s*\n",
    re.I | re.MULTILINE,
)
_RESP_RE = re.compile(
    r"(?:^|\n)\s*(?:responsibilities?|role|duties|what\s+you.ll\s+do|"
    r"what\s+you\s+will\s+do|job\s+overview|about\s+the\s+role)\s*[:\-]?\s*\n",
    re.I | re.MULTILINE,
)
_SKILLS_RE = re.compile(
    r"(?:^|\n)\s*(?:skills?|technical\s+skills?|skill\s+set|competencies?|"
    r"technologies?|tech\s+stack)\s*[:\-]?\s*\n",
    re.I | re.MULTILINE,
)
_EDU_RE = re.compile(
    r"(?:^|\n)\s*(?:education|qualification|academic|degree\s+requirements?)\s*[:\-]?\s*\n",
    re.I | re.MULTILINE,
)
_CERT_RE = re.compile(
    r"(?:^|\n)\s*(?:certifications?|certificates?|professional\s+certifications?)\s*[:\-]?\s*\n",
    re.I | re.MULTILINE,
)

# Bullet prefix patterns
_BULLET_RE = re.compile(r"^\s*(?:[•\-*–→▸◆○■]|\d+[.)]\s*)\s*", re.MULTILINE)

# Experience year patterns: "3+ years", "2-5 years", "minimum 3 years"
_EXP_YEARS_RE = re.compile(
    r"(\d+)\+?\s*(?:-\s*\d+)?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp(?:erience)?)?",
    re.I,
)

# Degree keywords for education extraction
_DEGREE_RE = re.compile(
    r"\b(b\.?tech|b\.?e\.?|b\.?sc|m\.?tech|m\.?e\.?|m\.?sc|mba|phd|ph\.?d|"
    r"bachelor|master|associate|diploma|degree)\b",
    re.I,
)

# Common JD phrases that contain inline skill mentions
_INLINE_SKILL_SPLIT_RE = re.compile(r"[,;|/]|\band\b|\bor\b", re.I)


@dataclass
class JobIntelligenceResult:
    """Structured extraction result from a job description."""

    required_skills: List[str] = field(default_factory=list)
    preferred_skills: List[str] = field(default_factory=list)
    optional_skills: List[str] = field(default_factory=list)
    domains: List[str] = field(default_factory=list)
    responsibilities: List[str] = field(default_factory=list)
    education_requirements: List[str] = field(default_factory=list)
    certification_requirements: List[str] = field(default_factory=list)
    min_experience_years: Optional[float] = None
    domain_profile: str = "software"
    # Ontology audit
    ontology_version: str = "mind_1.0"
    normalized_skills: List[str] = field(default_factory=list)
    raw_skill_candidates: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "required_skills": self.required_skills,
            "preferred_skills": self.preferred_skills,
            "optional_skills": self.optional_skills,
            "domains": self.domains,
            "responsibilities": self.responsibilities,
            "education_requirements": self.education_requirements,
            "certification_requirements": self.certification_requirements,
            "min_experience_years": self.min_experience_years,
            "domain_profile": self.domain_profile,
            "ontology_version": self.ontology_version,
        }


# ---------------------------------------------------------------------------
# JD Intelligence Parser
# ---------------------------------------------------------------------------

class JDIntelligenceParser:
    """
    Parse a raw job description into structured recruiter-grade intelligence.

    Re-uses:
      - MIND ontology for skill normalization
      - ResumeDomainHint for domain detection
      - ENGINEERING_TERM_MAP for engineering canonicalization
    """

    def parse(self, jd_text: str) -> JobIntelligenceResult:
        """Full pipeline: section split → candidates → ontology → result."""
        if not jd_text or not jd_text.strip():
            return JobIntelligenceResult()

        result = JobIntelligenceResult()

        # 1) Domain detection (same as resume pipeline)
        domain_hint = detect_resume_domain(jd_text)
        result.domain_profile = domain_hint.primary if domain_hint.primary != "general" else "software"
        result.domains = [domain_hint.primary] if domain_hint.primary != "general" else []

        # 2) Section-based text slices
        sections = self._split_sections(jd_text)

        # 3) Extract responsibilities
        result.responsibilities = self._extract_bullets(
            sections.get("responsibilities", ""), max_items=15
        )

        # 4) Extract education requirements
        result.education_requirements = self._extract_education(
            sections.get("education", "") + "\n" + jd_text[:500]
        )

        # 5) Extract certifications
        result.certification_requirements = self._extract_certifications(
            sections.get("certifications", "") + "\n" + jd_text
        )

        # 6) Extract experience years
        result.min_experience_years = self._extract_experience_years(jd_text)

        # 7) Skill candidates from all sections
        req_candidates = self._extract_skill_candidates(
            sections.get("required", "") + "\n" + sections.get("skills", "")
        )
        pref_candidates = self._extract_skill_candidates(sections.get("preferred", ""))
        all_candidates = self._extract_skill_candidates(jd_text)

        result.raw_skill_candidates = list(
            dict.fromkeys(req_candidates + pref_candidates + all_candidates)
        )[:120]

        # 8) Ontology normalization
        if is_ontology_ready():
            result = self._ontology_normalize(
                result, req_candidates, pref_candidates, domain_hint
            )
        else:
            # Fallback: use engineering term map + dedupe
            result.required_skills = self._dedupe(
                [normalize_engineering_term(s) for s in req_candidates[:30]]
            )
            result.preferred_skills = self._dedupe(
                [normalize_engineering_term(s) for s in pref_candidates[:20]]
            )

        logger.info(
            "JD parsed: required=%d preferred=%d optional=%d domains=%s exp=%.1f",
            len(result.required_skills),
            len(result.preferred_skills),
            len(result.optional_skills),
            result.domains,
            result.min_experience_years or 0,
        )
        return result

    # ------------------------------------------------------------------
    # Section splitting
    # ------------------------------------------------------------------

    def _split_sections(self, text: str) -> Dict[str, str]:
        """
        Split JD text into logical sections using header regex anchors.
        Returns dict of section_name → section_text.
        """
        sections: Dict[str, str] = {}
        patterns = [
            ("required",       _REQUIRED_RE),
            ("preferred",      _PREFERRED_RE),
            ("responsibilities", _RESP_RE),
            ("skills",         _SKILLS_RE),
            ("education",      _EDU_RE),
            ("certifications", _CERT_RE),
        ]

        # Find all boundaries sorted by position
        boundaries: List[tuple[int, str]] = []
        for name, pat in patterns:
            for m in pat.finditer(text):
                boundaries.append((m.end(), name))
        boundaries.sort(key=lambda x: x[0])

        # Extract text between consecutive boundaries
        for i, (start, name) in enumerate(boundaries):
            end = boundaries[i + 1][0] if i + 1 < len(boundaries) else len(text)
            sections[name] = text[start:end].strip()

        return sections

    # ------------------------------------------------------------------
    # Bullet point extraction (for responsibilities)
    # ------------------------------------------------------------------

    def _extract_bullets(self, text: str, max_items: int = 15) -> List[str]:
        if not text:
            return []
        lines = text.splitlines()
        bullets = []
        for line in lines:
            line = _BULLET_RE.sub("", line).strip()
            if len(line) >= 10 and len(line) <= 300:
                bullets.append(line)
        return bullets[:max_items]

    # ------------------------------------------------------------------
    # Skill candidate extraction
    # ------------------------------------------------------------------

    def _extract_skill_candidates(self, text: str) -> List[str]:
        """
        Extract skill token candidates from free-form text.

        Strategy:
          1. Extract bullet-point items
          2. Split inline comma/semicolon/or lists
          3. Normalize engineering terms
          4. Filter noise
        """
        if not text:
            return []

        candidates: List[str] = []
        seen: Set[str] = set()

        for line in text.splitlines():
            # Remove bullet prefix
            clean = _BULLET_RE.sub("", line).strip()
            if not clean:
                continue
            # Short lines are likely skill enumerations
            if len(clean) <= 80:
                parts = _INLINE_SKILL_SPLIT_RE.split(clean)
            else:
                # Long prose: split on separators only
                parts = re.split(r"[,;|]", clean)

            for part in parts:
                part = part.strip(" .()")
                # Skip parts that look like sentences or very long phrases
                if not part or len(part) < 2 or len(part) > 60:
                    continue
                if is_low_quality_token(part):
                    continue
                norm = normalize_engineering_term(part)
                key = norm.lower()
                if key not in seen:
                    seen.add(key)
                    candidates.append(norm)

        return candidates

    # ------------------------------------------------------------------
    # Education & certification extraction
    # ------------------------------------------------------------------

    def _extract_education(self, text: str) -> List[str]:
        reqs = []
        for line in text.splitlines():
            line = _BULLET_RE.sub("", line).strip()
            if _DEGREE_RE.search(line) and 5 <= len(line) <= 200:
                reqs.append(line[:200])
        return list(dict.fromkeys(reqs))[:5]

    def _extract_certifications(self, text: str) -> List[str]:
        certs = []
        cert_keywords = (
            "certified", "certification", "certificate", "aws ", "google cloud",
            "azure ", "cisco", "pmp", "cpa", "cfa", "isro", "aiaa", "sae",
        )
        for line in text.splitlines():
            clean = _BULLET_RE.sub("", line).strip()
            lower = clean.lower()
            if any(k in lower for k in cert_keywords) and 5 <= len(clean) <= 200:
                certs.append(clean[:200])
        return list(dict.fromkeys(certs))[:10]

    # ------------------------------------------------------------------
    # Experience years
    # ------------------------------------------------------------------

    def _extract_experience_years(self, text: str) -> Optional[float]:
        """Return minimum years of experience mentioned in JD."""
        matches = _EXP_YEARS_RE.findall(text)
        if not matches:
            return None
        years = [float(y) for y in matches]
        return min(years)  # minimum mentioned is the hard requirement

    # ------------------------------------------------------------------
    # Ontology normalization
    # ------------------------------------------------------------------

    def _ontology_normalize(
        self,
        result: JobIntelligenceResult,
        req_candidates: List[str],
        pref_candidates: List[str],
        domain_hint: ResumeDomainHint,
    ) -> JobIntelligenceResult:
        """
        Normalize skill candidates using the MIND ontology.
        Required and preferred candidates go through separate ontology runs
        so we can assign importance weights accurately.
        """
        try:
            service = OntologyService()

            # Normalise required skills
            req_direct, _, _ = service.normalizer.normalize_batch(req_candidates)
            req_names = self._dedupe([m.canonical_name for m in req_direct])

            # Normalise preferred skills (exclude already-required)
            req_set = {s.lower() for s in req_names}
            pref_direct, _, _ = service.normalizer.normalize_batch(pref_candidates)
            pref_names = self._dedupe(
                [m.canonical_name for m in pref_direct if m.canonical_name.lower() not in req_set]
            )

            # Optional: skills found in full JD but not in required/preferred sections
            all_direct, _, _ = service.normalizer.normalize_batch(result.raw_skill_candidates[:80])
            all_names = self._dedupe([m.canonical_name for m in all_direct])
            combined = req_set | {s.lower() for s in pref_names}
            opt_names = [s for s in all_names if s.lower() not in combined][:15]

            result.required_skills = req_names[:25]
            result.preferred_skills = pref_names[:20]
            result.optional_skills = opt_names[:15]
            result.normalized_skills = self._dedupe(req_names + pref_names + opt_names)
            result.ontology_version = service.cache.VERSION if hasattr(service.cache, "VERSION") else "mind_1.0"

        except Exception as exc:
            logger.warning("Ontology normalization failed for JD: %s", exc)
            # Graceful fallback to raw candidates
            result.required_skills = self._dedupe(req_candidates[:25])
            result.preferred_skills = self._dedupe(pref_candidates[:20])

        return result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _dedupe(items: List[str]) -> List[str]:
        seen: Set[str] = set()
        out = []
        for item in items:
            key = item.strip().lower()
            if key and key not in seen:
                seen.add(key)
                out.append(item.strip())
        return out


# Module-level singleton for reuse across requests
_parser_instance: Optional[JDIntelligenceParser] = None


def get_jd_parser() -> JDIntelligenceParser:
    global _parser_instance
    if _parser_instance is None:
        _parser_instance = JDIntelligenceParser()
    return _parser_instance
