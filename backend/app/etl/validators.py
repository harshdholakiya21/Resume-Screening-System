"""
Validation — Stage 3 of ETL pipeline.

Ensures normalized records meet minimum quality before Neon PostgreSQL insert.
"""

import logging
from dataclasses import dataclass, field

from app.etl.types import NormalizedJobRecord

logger = logging.getLogger(__name__)

MAX_COMPANY_LEN = 255
MAX_TITLE_LEN = 512
MAX_LOCATION_LEN = 512
MAX_EXPERIENCE_LEN = 255
MAX_SKILLS = 50


@dataclass
class ValidationResult:
    is_valid: bool
    record: NormalizedJobRecord
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def validate_record(record: NormalizedJobRecord) -> ValidationResult:
    errors: list[str] = []
    warnings: list[str] = []

    if not record.company_name:
        errors.append("company_name is required")
    elif len(record.company_name) > MAX_COMPANY_LEN:
        errors.append(f"company_name exceeds {MAX_COMPANY_LEN} characters")

    if not record.job_role:
        errors.append("job_role is required")
    elif len(record.job_role) > MAX_TITLE_LEN:
        errors.append(f"job_role exceeds {MAX_TITLE_LEN} characters")

    if record.location and len(record.location) > MAX_LOCATION_LEN:
        errors.append(f"location exceeds {MAX_LOCATION_LEN} characters")

    if record.experience and len(record.experience) > MAX_EXPERIENCE_LEN:
        errors.append(f"experience exceeds {MAX_EXPERIENCE_LEN} characters")

    if len(record.required_skills) > MAX_SKILLS:
        errors.append(f"too many skills (max {MAX_SKILLS})")

    if not record.required_skills:
        warnings.append("no skills extracted")

    if not record.job_link:
        warnings.append("missing or invalid job link")

    if not record.dedupe_hash:
        errors.append("dedupe_hash is required")

    is_valid = len(errors) == 0
    if warnings:
        logger.debug(
            "Row %s warnings: %s",
            record.row_index,
            "; ".join(warnings),
        )

    return ValidationResult(
        is_valid=is_valid,
        record=record,
        errors=errors,
        warnings=warnings,
    )


def validate_batch(records: list[NormalizedJobRecord]) -> tuple[list[ValidationResult], list[ValidationResult]]:
    """Split records into valid and invalid validation results."""
    valid: list[ValidationResult] = []
    invalid: list[ValidationResult] = []

    for record in records:
        result = validate_record(record)
        if result.is_valid:
            valid.append(result)
        else:
            invalid.append(result)

    return valid, invalid
