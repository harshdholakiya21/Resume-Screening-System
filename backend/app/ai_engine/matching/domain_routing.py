"""
Domain-first recruitment routing — primary signal before semantic skill overlap.

Architecture (embedding-ready):
  1. CandidateDomainContext — primary/secondary families + confidence from extraction + text signals
  2. JobRoleIntelligence — classified dataset roles (domain, role family, tech cluster)
  3. DomainRouter — compatibility matrix, hard gates, explainability audit

Generic skills (Git, Python, C++) must NOT route aerospace resumes into web/JS roles.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple

from app.utils.entity_cleanup import ResumeDomainHint, detect_resume_domain

# ---------------------------------------------------------------------------
# Domain families & specialties (recruiter taxonomy)
# ---------------------------------------------------------------------------

DOMAIN_FAMILIES: Tuple[str, ...] = (
    "software",
    "aerospace",
    "mechanical",
    "electrical",
    "finance",
    "healthcare",
    "general",
)

# Map resume extraction labels → routing family
EXTRACTED_DOMAIN_TO_FAMILY: Dict[str, str] = {
    "full stack development": "software",
    "ai/ml": "software",
    "cloud computing": "software",
    "cybersecurity": "software",
    "data science": "software",
    "devops": "software",
    "mobile development": "software",
    "aerospace engineering": "aerospace",
    "mechanical engineering": "mechanical",
}

# Skills that overlap across domains but must not drive cross-domain ranking
GENERIC_SKILL_TOKENS: FrozenSet[str] = frozenset({
    "git", "github", "python", "c++", "c", "java", "sql", "javascript",
    "typescript", "linux", "ms office", "excel", "communication",
    "problem solving", "teamwork", "agile",
})

# Role families — used for hard gating incompatible job titles
ROLE_FAMILIES: Tuple[str, ...] = (
    "web_development",
    "frontend",
    "backend",
    "full_stack",
    "devops",
    "data_science",
    "mobile",
    "mern_stack",
    "javascript_developer",
    "software_general",
    "aerospace_engineering",
    "cfd_fea",
    "avionics",
    "propulsion",
    "aircraft_structures",
    "mechanical_design",
    "manufacturing",
    "thermal_simulation",
    "embedded_systems",
    "vlsi_electronics",
    "finance_analyst",
    "healthcare_clinical",
    "general",
)

# Compatibility: candidate_family -> compatible job families (0–1 weight in matrix)
COMPATIBILITY_MATRIX: Dict[str, Dict[str, float]] = {
    "aerospace": {
        "aerospace": 1.0,
        "mechanical": 0.55,
        "electrical": 0.35,
        "software": 0.08,
        "general": 0.25,
    },
    "mechanical": {
        "mechanical": 1.0,
        "aerospace": 0.50,
        "electrical": 0.40,
        "software": 0.10,
        "general": 0.25,
    },
    "electrical": {
        "electrical": 1.0,
        "software": 0.45,  # embedded / firmware roles only (refined by role family)
        "mechanical": 0.30,
        "aerospace": 0.25,
        "general": 0.25,
    },
    "software": {
        "software": 1.0,
        "general": 0.30,
        "electrical": 0.20,
        "mechanical": 0.05,
        "aerospace": 0.05,
    },
    "finance": {"finance": 1.0, "general": 0.2, "software": 0.15},
    "healthcare": {"healthcare": 1.0, "general": 0.2, "software": 0.10},
    "general": {f: 0.35 for f in DOMAIN_FAMILIES},
}

# Hard block: candidate family -> job role families that must not rank highly
HARD_REJECT_ROLE_FAMILIES: Dict[str, FrozenSet[str]] = {
    "aerospace": frozenset({
        "web_development", "frontend", "backend", "full_stack", "mern_stack",
        "javascript_developer", "mobile", "devops", "data_science",
    }),
    "mechanical": frozenset({
        "web_development", "frontend", "mern_stack", "javascript_developer",
        "mobile", "data_science",
    }),
}

# Title/skill patterns → role family (order matters — first match wins)
_ROLE_FAMILY_RULES: List[Tuple[str, List[str]]] = [
    ("mern_stack", [r"\bmern\b", r"\bmongo.*express.*react"]),
    ("javascript_developer", [r"\bjavascript\s+developer", r"\bjs\s+developer", r"\bnode\.?js\s+developer"]),
    ("web_development", [r"\bweb\s+develop", r"\bhtml\s+developer", r"\bhtml/css"]),
    ("frontend", [r"\bfrontend\b", r"\bfront[\s-]?end", r"\breact\b(?!\s+native)", r"\bangular\b", r"\bvue\b"]),
    ("full_stack", [r"\bfull[\s-]?stack", r"\bfullstack"]),
    ("backend", [r"\bbackend\b", r"\bback[\s-]?end", r"\bapi\s+developer"]),
    ("devops", [r"\bdevops\b", r"\bsre\b", r"\bsite\s+reliability"]),
    ("data_science", [r"\bdata\s+scientist", r"\bmachine\s+learning\s+engineer", r"\bai/ml"]),
    ("mobile", [r"\bandroid\b", r"\bios\b", r"\bflutter\b", r"\breact\s+native"]),
    ("cfd_fea", [r"\bcfd\b", r"\bfea\b", r"\bfinite\s+element", r"\bansys\b", r"\bnastran\b"]),
    ("avionics", [r"\bavionics\b", r"\bflight\s+control"]),
    ("propulsion", [r"\bpropulsion\b", r"\bcombustion\b"]),
    ("aircraft_structures", [r"\baircraft\s+struct", r"\bstructural\s+analysis", r"\baerodynamic"]),
    ("aerospace_engineering", [r"\baerospace\b", r"\baeronautical\b", r"\baircraft\b"]),
    ("thermal_simulation", [r"\bthermal\b", r"\bheat\s+transfer"]),
    ("manufacturing", [r"\bmanufacturing\b", r"\bproduction\s+engineer"]),
    ("mechanical_design", [r"\bmechanical\s+design", r"\bsolidworks\b", r"\bcad\b", r"\bautocad\b"]),
    ("embedded_systems", [r"\bembedded\b", r"\bfirmware\b", r"\bfpga\b", r"\bvlsi\b"]),
    ("vlsi_electronics", [r"\bvlsi\b", r"\bverilog\b", r"\belectronics\s+engineer"]),
    ("software_general", [r"\bsoftware\s+engineer", r"\bdeveloper\b", r"\bprogrammer"]),
]

# Specialty signals per family (boost domain-specific overlap)
FAMILY_SPECIALTY_TOKENS: Dict[str, FrozenSet[str]] = {
    "aerospace": frozenset({
        "ansys", "nastran", "patran", "catia", "cfd", "fea", "aerodynamic",
        "propulsion", "avionics", "aircraft", "aeronautical", "flight mechanics",
        "structural analysis", "finite element",
    }),
    "mechanical": frozenset({
        "solidworks", "autocad", "creo", "hvac", "thermodynamics", "gd&t",
        "manufacturing", "mechanical design", "fea",
    }),
    "software": frozenset({
        "react", "node.js", "django", "fastapi", "kubernetes", "aws", "docker",
        "typescript", "rest api", "microservices", "spring boot",
    }),
    "electrical": frozenset({
        "embedded", "fpga", "verilog", "pcb", "power systems", "control systems",
        "microcontroller", "rtos",
    }),
}


@dataclass
class DomainScoreEntry:
    """One detected domain with recruiter-facing confidence (0–100)."""

    family: str
    label: str
    confidence: float
    source: str = "combined"  # extraction | text_signals | combined


@dataclass
class CandidateDomainContext:
    """Primary routing context for a candidate — evaluated before semantic scoring."""

    primary_family: str = "general"
    primary_label: str = "General"
    primary_confidence: float = 0.0
    secondary_family: Optional[str] = None
    secondary_confidence: float = 0.0
    domain_scores: List[DomainScoreEntry] = field(default_factory=list)
    compatible_families: List[str] = field(default_factory=list)
    rejected_families: List[str] = field(default_factory=list)
    specialty_skill_hits: List[str] = field(default_factory=list)
    cross_domain_allowed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "primary_family": self.primary_family,
            "primary_label": self.primary_label,
            "primary_confidence": round(self.primary_confidence, 1),
            "secondary_family": self.secondary_family,
            "secondary_confidence": round(self.secondary_confidence, 1),
            "domain_scores": [
                {
                    "family": d.family,
                    "label": d.label,
                    "confidence": round(d.confidence, 1),
                    "source": d.source,
                }
                for d in self.domain_scores
            ],
            "compatible_families": self.compatible_families,
            "rejected_families": self.rejected_families,
            "specialty_skill_hits": self.specialty_skill_hits[:20],
            "cross_domain_allowed": self.cross_domain_allowed,
        }


@dataclass
class JobRoleIntelligence:
    """Classified dataset role — stored in job_role.raw_metadata / job.jd_parsed."""

    primary_domain: str = "general"
    secondary_domain: Optional[str] = None
    role_family: str = "general"
    technology_cluster: List[str] = field(default_factory=list)
    domain_profile: str = "software"  # scoring profile key
    classification_confidence: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "primary_domain": self.primary_domain,
            "secondary_domain": self.secondary_domain,
            "role_family": self.role_family,
            "technology_cluster": self.technology_cluster[:15],
            "domain_profile": self.domain_profile,
            "classification_confidence": round(self.classification_confidence, 1),
        }


@dataclass
class DomainGateResult:
    """Outcome of domain-first filter for one candidate ↔ job pair."""

    allowed: bool
    compatibility: float  # 0–1
    gate_factor: float  # multiplier applied to final score (0–1)
    penalty_points: float  # subtracted from domain component
    reason: str
    hard_reject: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "allowed": self.allowed,
            "compatibility": round(self.compatibility, 3),
            "gate_factor": round(self.gate_factor, 3),
            "penalty_points": round(self.penalty_points, 1),
            "reason": self.reason,
            "hard_reject": self.hard_reject,
        }


@dataclass
class DomainRoutingAudit:
    """Recruiter explainability for auto-screen / ranking."""

    candidate_context: Dict[str, Any] = field(default_factory=dict)
    roles_considered: int = 0
    roles_gated_out: int = 0
    compatible_role_families: List[str] = field(default_factory=list)
    rejected_role_families: List[str] = field(default_factory=list)
    gated_samples: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "candidate_context": self.candidate_context,
            "roles_considered": self.roles_considered,
            "roles_gated_out": self.roles_gated_out,
            "compatible_role_families": self.compatible_role_families,
            "rejected_role_families": self.rejected_role_families,
            "gated_samples": self.gated_samples[:12],
        }


def _normalize_family(name: str) -> str:
    key = (name or "").lower().strip().replace("_", " ")
    if key in DOMAIN_FAMILIES:
        return key
    return EXTRACTED_DOMAIN_TO_FAMILY.get(key, key if key in DOMAIN_FAMILIES else "general")


def _family_label(family: str) -> str:
    labels = {
        "software": "Software Engineering",
        "aerospace": "Aerospace Engineering",
        "mechanical": "Mechanical Engineering",
        "electrical": "Electrical / Embedded",
        "finance": "Finance",
        "healthcare": "Healthcare",
        "general": "General",
    }
    return labels.get(family, family.replace("_", " ").title())


def classify_role_family(title: str, skills: Optional[List[str]] = None) -> str:
    """Infer role family from job title + required skills."""
    blob = f"{title} {' '.join(skills or [])}".lower()
    for family, patterns in _ROLE_FAMILY_RULES:
        for pat in patterns:
            if re.search(pat, blob, re.I):
                return family
    return "general"


def classify_job_role_intelligence(
    title: str,
    required_skills: Optional[List[str]] = None,
    experience: Optional[str] = None,
) -> JobRoleIntelligence:
    """
    Classify a dataset job role for domain-first routing.
    Used at template activation and ETL backfill.
    """
    skills = [str(s).lower() for s in (required_skills or []) if s]
    combined = f"{title} {' '.join(skills)} {experience or ''}"
    hint = detect_resume_domain(combined)
    primary = hint.primary if hint.primary != "general" else "software"

    # Refine: web/JS titles → software even if only generic skills listed
    role_family = classify_role_family(title, skills)
    if role_family in (
        "web_development", "frontend", "javascript_developer", "mern_stack",
        "full_stack", "backend", "mobile", "devops", "data_science",
    ):
        primary = "software"

    if role_family in ("cfd_fea", "avionics", "propulsion", "aircraft_structures", "aerospace_engineering"):
        primary = "aerospace"
    elif role_family in ("mechanical_design", "manufacturing", "thermal_simulation"):
        primary = "mechanical"
    elif role_family in ("embedded_systems", "vlsi_electronics"):
        primary = "electrical"

    secondary: Optional[str] = None
    if hint.scores:
        ordered = sorted(hint.scores.items(), key=lambda x: -x[1])
        if len(ordered) > 1 and ordered[1][0] != primary:
            secondary = ordered[1][0]

    cluster: List[str] = []
    for sk in skills[:30]:
        if sk in GENERIC_SKILL_TOKENS:
            continue
        for fam, tokens in FAMILY_SPECIALTY_TOKENS.items():
            if sk in tokens or any(t in sk for t in tokens):
                if sk not in cluster:
                    cluster.append(sk)
                break

    confidence = min(100.0, hint.confidence * 100 + (10 if role_family != "general" else 0))

    return JobRoleIntelligence(
        primary_domain=primary,
        secondary_domain=secondary,
        role_family=role_family,
        technology_cluster=cluster[:12],
        domain_profile=primary if primary in DOMAIN_FAMILIES else "software",
        classification_confidence=confidence,
    )


def build_candidate_domain_context(
    *,
    extracted_domains: Optional[List[str]] = None,
    resume_text: str = "",
    skills: Optional[List[str]] = None,
    experience_titles: Optional[List[str]] = None,
    summary: Optional[str] = None,
) -> CandidateDomainContext:
    """
    Build domain-first routing context from extraction labels + text signals.
    Confidence is normalized to 0–100 for recruiter UI.
    """
    text_parts = [resume_text, summary or "", " ".join(experience_titles or [])]
    hint = detect_resume_domain("\n".join(text_parts))

    # Merge extraction domain labels into family scores
    family_scores: Dict[str, float] = dict(hint.scores)
    label_entries: List[DomainScoreEntry] = []

    for label in extracted_domains or []:
        fam = _normalize_family(label)
        family_scores[fam] = family_scores.get(fam, 0) + 3.0
        label_entries.append(
            DomainScoreEntry(
                family=fam,
                label=label,
                confidence=0.0,  # filled after normalize
                source="extraction",
            )
        )

    if not family_scores:
        return CandidateDomainContext(
            primary_family="general",
            primary_label="General",
            compatible_families=["general"],
        )

    total = sum(family_scores.values()) or 1.0
    sorted_families = sorted(family_scores.items(), key=lambda x: -x[1])

    primary_family = sorted_families[0][0]
    primary_conf = (sorted_families[0][1] / total) * 100.0

    secondary_family: Optional[str] = None
    secondary_conf = 0.0
    if len(sorted_families) > 1:
        secondary_family = sorted_families[1][0]
        secondary_conf = (sorted_families[1][1] / total) * 100.0

    # Build display scores (extraction labels + families)
    domain_scores: List[DomainScoreEntry] = []
    seen_labels: Set[str] = set()
    for entry in label_entries:
        entry.confidence = round((family_scores.get(entry.family, 0) / total) * 100, 1)
        domain_scores.append(entry)
        seen_labels.add(entry.family)

    for fam, score in sorted_families[:5]:
        if fam not in seen_labels:
            domain_scores.append(
                DomainScoreEntry(
                    family=fam,
                    label=_family_label(fam),
                    confidence=round((score / total) * 100, 1),
                    source="text_signals",
                )
            )

    compat_matrix = COMPATIBILITY_MATRIX.get(primary_family, COMPATIBILITY_MATRIX["general"])
    compatible = [f for f, w in compat_matrix.items() if w >= 0.35]
    rejected = [f for f in DOMAIN_FAMILIES if f not in compatible and f != primary_family]

    skill_set = {str(s).lower().strip() for s in (skills or []) if s}
    specialty_hits = sorted(
        skill_set & FAMILY_SPECIALTY_TOKENS.get(primary_family, frozenset())
    )

    return CandidateDomainContext(
        primary_family=primary_family,
        primary_label=_family_label(primary_family),
        primary_confidence=round(primary_conf, 1),
        secondary_family=secondary_family,
        secondary_confidence=round(secondary_conf, 1),
        domain_scores=domain_scores[:8],
        compatible_families=compatible,
        rejected_families=rejected,
        specialty_skill_hits=specialty_hits,
        cross_domain_allowed=primary_family == "software" and primary_conf < 70,
    )


def domain_compatibility(candidate_family: str, job_family: str) -> float:
    """Matrix lookup: how compatible are two domain families (0–1)."""
    cf = _normalize_family(candidate_family)
    jf = _normalize_family(job_family)
    return COMPATIBILITY_MATRIX.get(cf, COMPATIBILITY_MATRIX["general"]).get(jf, 0.15)


def evaluate_domain_gate(
    candidate: CandidateDomainContext,
    job_intel: JobRoleIntelligence,
    *,
    role_title: str = "",
) -> DomainGateResult:
    """
    Hard domain gating + soft compatibility factor for scoring multiplier.
    """
    # Undifferentiated profiles: defer to skill/ontology scoring (backward compatible)
    if (
        candidate.primary_family in ("general", "")
        or candidate.primary_confidence < 30.0
    ):
        return DomainGateResult(
            allowed=True,
            compatibility=0.65,
            gate_factor=1.0,
            penalty_points=0.0,
            reason="Skill-led routing (domain confidence below threshold)",
            hard_reject=False,
        )

    job_family = job_intel.primary_domain
    role_family = job_intel.role_family
    compat = domain_compatibility(candidate.primary_family, job_family)

    hard_rejects = HARD_REJECT_ROLE_FAMILIES.get(candidate.primary_family, frozenset())
    if role_family in hard_rejects and not candidate.cross_domain_allowed:
        return DomainGateResult(
            allowed=False,
            compatibility=compat,
            gate_factor=0.12,
            penalty_points=85.0,
            reason=(
                f"Hard gate: {candidate.primary_label} resume vs "
                f"{role_family.replace('_', ' ')} role ({role_title or 'job'})"
            ),
            hard_reject=True,
        )

    if compat < 0.15 and not candidate.cross_domain_allowed:
        return DomainGateResult(
            allowed=False,
            compatibility=compat,
            gate_factor=0.18,
            penalty_points=75.0,
            reason=(
                f"Domain mismatch: {candidate.primary_family} candidate vs "
                f"{job_family} role family"
            ),
            hard_reject=True,
        )

    # Soft gate — allow but penalize weak alignment
    conf_mult = min(1.15, 0.75 + (candidate.primary_confidence / 100.0) * 0.4)
    gate_factor = min(1.0, compat * conf_mult)
    if compat < 0.35:
        gate_factor *= 0.55
        penalty = 40.0
        reason = f"Weak cross-domain alignment ({compat:.0%})"
    elif compat < 0.6:
        gate_factor *= 0.82
        penalty = 18.0
        reason = f"Partial domain alignment ({compat:.0%})"
    else:
        penalty = 0.0
        reason = f"Strong domain alignment ({compat:.0%})"

    return DomainGateResult(
        allowed=True,
        compatibility=compat,
        gate_factor=round(gate_factor, 3),
        penalty_points=penalty,
        reason=reason,
        hard_reject=False,
    )


def specialty_skill_overlap(
    candidate_skills: Set[str],
    job_skills: Set[str],
    primary_family: str,
) -> Tuple[float, float]:
    """
    Returns (specialty_overlap_ratio, generic_overlap_ratio).
    Specialty overlap should dominate routing; generic overlap is down-weighted.
    """
    if not job_skills:
        return 0.0, 0.0

    specialty = FAMILY_SPECIALTY_TOKENS.get(primary_family, frozenset())
    spec_cand = {s for s in candidate_skills if s in specialty or any(t in s for t in specialty)}
    gen_cand = candidate_skills - spec_cand

    spec_job = {s for s in job_skills if s in specialty or any(t in s for t in specialty)}
    gen_job = job_skills - spec_job

    spec_overlap = len(spec_cand & spec_job) / max(1, len(spec_job)) if spec_job else 0.0
    gen_overlap = len(gen_cand & gen_job) / max(1, len(gen_job)) if gen_job else 0.0
    return spec_overlap, gen_overlap


def prefilter_role_score(
    candidate: CandidateDomainContext,
    job_intel: JobRoleIntelligence,
    candidate_skills: Set[str],
    role_skills: Set[str],
    role_title: str,
) -> Tuple[float, DomainGateResult]:
    """
    Domain-first prefilter score (before full semantic match).
    Combines gate compatibility, specialty overlap, minimal generic overlap.
    """
    gate = evaluate_domain_gate(candidate, job_intel, role_title=role_title)
    if not gate.allowed:
        return 0.0, gate

    spec_ov, gen_ov = specialty_skill_overlap(
        candidate_skills, role_skills, candidate.primary_family
    )
    # Domain-first weights: compatibility 45%, specialty 40%, generic 15%
    score = (
        gate.compatibility * 0.45
        + spec_ov * 0.40
        + gen_ov * 0.15
    ) * gate.gate_factor
    return score, gate


def job_role_intelligence_from_role(role: Any) -> JobRoleIntelligence:
    """Load cached classification from job_role.raw_metadata or classify on the fly."""
    meta = getattr(role, "raw_metadata", None) or {}
    cached = meta.get("role_intelligence") if isinstance(meta, dict) else None
    if cached:
        return JobRoleIntelligence(
            primary_domain=cached.get("primary_domain", "general"),
            secondary_domain=cached.get("secondary_domain"),
            role_family=cached.get("role_family", "general"),
            technology_cluster=list(cached.get("technology_cluster") or []),
            domain_profile=cached.get("domain_profile", "software"),
            classification_confidence=float(cached.get("classification_confidence") or 0),
        )
    return classify_job_role_intelligence(
        getattr(role, "title", "") or "",
        list(getattr(role, "required_skills", None) or []),
        getattr(role, "experience", None),
    )


def apply_domain_score_adjustment(
    overall_score: float,
    gate: DomainGateResult,
    domain_alignment_pct: float,
    candidate: CandidateDomainContext,
) -> Tuple[float, Dict[str, float]]:
    """
    Apply domain confidence multiplier and mismatch penalties to final score.
    Returns adjusted overall + domain routing breakdown for UI.
    """
    conf_mult = 0.70 + (candidate.primary_confidence / 100.0) * 0.35
    adjusted_domain = max(0.0, domain_alignment_pct - gate.penalty_points)
    weighted_domain = adjusted_domain * gate.gate_factor * conf_mult

    # Domain alignment should materially move the needle vs generic skills
    domain_boost = weighted_domain * 0.22  # up to ~22 pts from domain lane
    penalized = overall_score * gate.gate_factor + domain_boost - (gate.penalty_points * 0.15)
    if gate.hard_reject:
        penalized = min(penalized, 32.0)

    final = round(min(100.0, max(0.0, penalized)), 2)
    extras = {
        "domain_gate_factor": gate.gate_factor,
        "domain_compatibility": gate.compatibility * 100,
        "domain_confidence_multiplier": round(conf_mult, 3),
        "domain_routing_penalty": gate.penalty_points,
        "domain_adjusted_component": round(weighted_domain, 1),
    }
    return final, extras
