"""
Reusable ontology service layer — startup load, cache access, extraction orchestration.

Single entry point for:
  - Application lifespan (warm cache)
  - Resume intelligence pipeline
  - Future semantic search / ranking modules
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

from app.config import get_settings
from app.ontology.cache import OntologyCache
from app.ontology.inferencer import OntologyInferencer
from app.ontology.loader import load_ontology_bundle
from app.ontology.normalizer import OntologyNormalizer
from app.quality.skill_dedup import dedupe_resolved_skills
from app.quality.thresholds import get_quality_thresholds
from app.utils.entity_cleanup import (
    ResumeDomainHint,
    is_low_quality_token,
    is_section_label_token,
    repair_semantic_tokens,
    should_allow_ontology_category,
)
from app.ontology.types import OntologyExtractionReport, ResolvedSkill

logger = logging.getLogger(__name__)

_cache: Optional[OntologyCache] = None


def get_ontology_cache() -> OntologyCache:
    """Return warmed cache; raises if startup load was skipped."""
    global _cache
    if _cache is None or not _cache.is_loaded:
        raise RuntimeError(
            "MIND ontology cache is not loaded. Ensure init_ontology() runs at startup."
        )
    return _cache


def is_ontology_ready() -> bool:
    return _cache is not None and _cache.is_loaded


def init_ontology(
    skills_path: Optional[Path] = None,
    concepts_path: Optional[Path] = None,
) -> OntologyCache:
    """
    Load MIND JSON, build in-memory indexes. Idempotent per process.
    Called from FastAPI lifespan before serving traffic.
    """
    global _cache
    settings = get_settings()
    base = Path(__file__).resolve().parents[1]  # app/

    skills_file = skills_path or (base / settings.mind_ontology_skills_path)
    concepts_file = concepts_path or (base / settings.mind_ontology_concepts_path)

    skills, concepts = load_ontology_bundle(skills_file, concepts_file)
    cache = OntologyCache()
    cache.build(skills, concepts)
    _cache = cache
    logger.info(
        "MIND ontology initialized (skills=%d, aliases=%d)",
        cache.skill_count,
        cache.alias_count,
    )
    return cache


class OntologyService:
    """High-level API for ontology-driven resume skill intelligence."""

    def __init__(self, cache: Optional[OntologyCache] = None) -> None:
        self.cache = cache or get_ontology_cache()
        self.normalizer = OntologyNormalizer(self.cache)
        self.inferencer = OntologyInferencer(
            self.cache,
            max_depth=get_settings().ontology_infer_depth,
        )

    def extract_from_resume_text(
        self,
        full_text: str,
        skills_section: str,
        candidate_name: Optional[str] = None,
        legacy_vocab_tokens: Optional[List[str]] = None,
        domain_hint: Optional[ResumeDomainHint] = None,
    ) -> tuple[dict[str, List[str]], OntologyExtractionReport]:
        """
        Ontology-driven skill pipeline:
          raw candidates -> normalize -> canonical map -> infer -> categorize
        """
        report = OntologyExtractionReport(ontology_version=OntologyCache.VERSION)
        thresholds = get_quality_thresholds()
        hint = domain_hint or ResumeDomainHint()
        is_software = hint.primary in ("software", "general")
        # Domain-sensitive scan limits — reduce aerospace/mechanical overmatching
        phrase_limit = 80 if is_software else 28
        ngram_max = 5 if is_software else 3

        # 1) Candidates from skills section chunks
        section_candidates = self.normalizer.extract_section_candidates(skills_section)

        # 2) N-gram + phrase scan — skills section only when present (reduces over-matching)
        skills_block = (skills_section or "").strip()
        if len(skills_block) >= 8:
            scan_text = skills_block
        elif not is_software:
            # Non-software: scan skills + summary header only, not full resume body
            scan_text = f"{skills_block}\n{(full_text or '')[:1200]}".strip()
        else:
            scan_text = f"{skills_block}\n{full_text}".strip()

        ngram_hits = self.cache.scan_ngrams(scan_text, max_n=ngram_max)
        phrase_hits = self.cache.scan_phrases_sorted(scan_text, limit=phrase_limit)

        raw_tokens: List[str] = list(section_candidates)
        for record, phrase in ngram_hits + phrase_hits:
            if (
                is_low_quality_token(phrase)
                or is_low_quality_token(record.name)
                or is_section_label_token(phrase)
            ):
                continue
            raw_tokens.append(record.name)
            raw_tokens.append(phrase)

        if legacy_vocab_tokens:
            raw_tokens.extend(legacy_vocab_tokens)

        raw_tokens, pre_rejected = repair_semantic_tokens(raw_tokens)

        # 3) Normalize & filter noise
        direct, rejected, norm_log = self.normalizer.normalize_batch(
            raw_tokens,
            candidate_name=candidate_name,
        )
        direct = dedupe_resolved_skills(direct, max_items=thresholds.max_direct_skills)
        direct = [
            m for m in direct
            if m.confidence >= thresholds.ontology_direct_min
            or m.source == "vocabulary"
        ]

        # 4) Implied skills (confidence-gated, capped, domain-aware suppression)
        inferred_raw, suppressed_inferences = self.inferencer.infer_implied(
            direct,
            min_confidence=thresholds.ontology_inferred_min,
            domain_hint=hint,  # enables domain-aware suppression
        )

        inferred = dedupe_resolved_skills(inferred_raw, max_items=thresholds.max_inferred_skills)
        inferred = [m for m in inferred if m.confidence >= thresholds.ontology_inferred_min]

        report.rejected_tokens = pre_rejected + rejected
        report.normalization_log = norm_log
        report.direct_matches = direct
        report.inferred_matches = inferred
        report.suppressed_inferences = suppressed_inferences
        report.canonical_skill_count = len({m.canonical_name for m in direct})
        report.inferred_skill_count = len(inferred)

        # Categorized buckets: direct + high-confidence inferred (domain guards)
        combined = dedupe_resolved_skills(
            direct + inferred,
            max_items=thresholds.max_total_skills,
        )
        categorized = self.inferencer.categorize_resolved(
            combined,
            domain_hint=hint,
            allow_category_fn=should_allow_ontology_category,
        )

        if rejected:
            logger.info(
                "Ontology rejected %d tokens (sample: %s)",
                len(rejected),
                rejected[:8],
            )
        if norm_log:
            logger.info("Ontology normalizations: %s", norm_log[:10])
        if inferred:
            logger.info(
                "Ontology inferred %d skills (e.g. %s)",
                len(inferred),
                [m.canonical_name for m in inferred[:5]],
            )

        return categorized, report
