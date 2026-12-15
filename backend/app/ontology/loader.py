"""
Load and validate MIND Tech Ontology JSON datasets.

Ingestion runs at startup (in-memory cache) and optionally seeds PostgreSQL
master_skills for cross-resume analytics and future vector search.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.ontology.types import OntologyConceptRecord, OntologySkillRecord

logger = logging.getLogger(__name__)

REQUIRED_SKILL_FIELDS = ("name",)
LIST_FIELDS = (
    "synonyms",
    "type",
    "technicalDomains",
    "impliesKnowingSkills",
    "impliesKnowingConcepts",
    "conceptualAspects",
    "supportedProgrammingLanguages",
    "specificToFrameworks",
    "adapterForToolOrService",
    "associatedToApplicationDomains",
)


def _as_str_list(value: Any) -> List[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, list):
        return [str(v).strip() for v in value if v and str(v).strip()]
    return []


def _validate_skill_entry(entry: Dict[str, Any], index: int) -> None:
    for field in REQUIRED_SKILL_FIELDS:
        if field not in entry or not str(entry[field]).strip():
            raise ValueError(f"Skill entry #{index} missing required field: {field}")
    for field in LIST_FIELDS:
        val = entry.get(field)
        if val is not None and not isinstance(val, (list, str)):
            raise ValueError(f"Skill entry #{index} field {field} must be list or str")


def _parse_skill(entry: Dict[str, Any]) -> OntologySkillRecord:
    frameworks = (
        _as_str_list(entry.get("specificToFrameworks"))
        + _as_str_list(entry.get("adapterForToolOrService"))
        + _as_str_list(entry.get("implementsPatterns"))
        + _as_str_list(entry.get("implementsPatternsByDefault"))
    )
    return OntologySkillRecord(
        name=str(entry["name"]).strip(),
        synonyms=tuple(_as_str_list(entry.get("synonyms"))),
        skill_types=tuple(_as_str_list(entry.get("type"))),
        technical_domains=tuple(_as_str_list(entry.get("technicalDomains"))),
        implied_skills=tuple(_as_str_list(entry.get("impliesKnowingSkills"))),
        implied_concepts=tuple(_as_str_list(entry.get("impliesKnowingConcepts"))),
        conceptual_aspects=tuple(_as_str_list(entry.get("conceptualAspects"))),
        supported_languages=tuple(_as_str_list(entry.get("supportedProgrammingLanguages"))),
        frameworks_tools=tuple(frameworks),
        application_domains=tuple(_as_str_list(entry.get("associatedToApplicationDomains"))),
        raw=entry,
    )


def _parse_concept(entry: Dict[str, Any]) -> OntologyConceptRecord:
    return OntologyConceptRecord(
        name=str(entry["name"]).strip(),
        synonyms=tuple(_as_str_list(entry.get("synonyms"))),
        categories=tuple(_as_str_list(entry.get("category"))),
    )


def load_skills_json(path: Path) -> List[OntologySkillRecord]:
    """Load __aggregated_skills.json with structural validation."""
    if not path.is_file():
        raise FileNotFoundError(f"Ontology skills file not found: {path}")

    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)

    if not isinstance(data, list):
        raise ValueError(f"Expected JSON array in {path.name}")

    records: List[OntologySkillRecord] = []
    skipped = 0
    for i, entry in enumerate(data):
        if not isinstance(entry, dict):
            skipped += 1
            continue
        try:
            _validate_skill_entry(entry, i)
            records.append(_parse_skill(entry))
        except ValueError as exc:
            logger.warning("Skipping invalid skill at index %d: %s", i, exc)
            skipped += 1

    logger.info(
        "Loaded %d MIND skills from %s (%d skipped)",
        len(records),
        path.name,
        skipped,
    )
    return records


def load_concepts_json(path: Path) -> List[OntologyConceptRecord]:
    """Load __aggregated_concepts.json."""
    if not path.is_file():
        raise FileNotFoundError(f"Ontology concepts file not found: {path}")

    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)

    if not isinstance(data, list):
        raise ValueError(f"Expected JSON array in {path.name}")

    records: List[OntologyConceptRecord] = []
    for entry in data:
        if isinstance(entry, dict) and entry.get("name"):
            records.append(_parse_concept(entry))

    logger.info("Loaded %d MIND concepts from %s", len(records), path.name)
    return records


def load_ontology_bundle(
    skills_path: Path,
    concepts_path: Path,
) -> Tuple[List[OntologySkillRecord], List[OntologyConceptRecord]]:
    """Load both ontology files; primary entry for startup."""
    skills = load_skills_json(skills_path)
    concepts = load_concepts_json(concepts_path)
    if not skills:
        raise RuntimeError("MIND ontology skills dataset is empty after validation")
    return skills, concepts
