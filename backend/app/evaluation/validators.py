"""
Validation helpers — ground truth sanity checks and prediction validation.
"""

from __future__ import annotations

from typing import List, Tuple

from app.evaluation.types import GroundTruthProfile


def validate_ground_truth(profile: GroundTruthProfile) -> Tuple[bool, List[str]]:
    """Ensure profile has minimum fields for benchmarking."""
    errors: List[str] = []
    if not profile.person_id:
        errors.append("missing person_id")
    if not profile.skills and not profile.experience and not profile.education:
        errors.append("no skills, experience, or education")
    return len(errors) == 0, errors


def validate_extraction_result(has_skills: bool, has_sections: bool) -> Tuple[bool, List[str]]:
    warnings: List[str] = []
    if not has_skills:
        warnings.append("empty_skills")
    if not has_sections:
        warnings.append("low_section_coverage")
    return len(warnings) == 0, warnings
