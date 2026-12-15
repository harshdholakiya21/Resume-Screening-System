"""Internal ETL data contracts (pre-validation / pre-persistence)."""

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional


@dataclass
class RawJobRow:
    """Single row extracted from an Excel sheet before transformation."""

    source_sheet: str
    employment_type: str
    row_index: int
    company_name: Optional[str] = None
    job_role: Optional[str] = None
    job_link: Optional[str] = None
    location: Optional[str] = None
    experience: Optional[str] = None
    skills_raw: Optional[str] = None
    posted_date_raw: Optional[Any] = None
    status: Optional[str] = None


@dataclass
class NormalizedJobRecord:
    """Cleaned record ready for validation and DB upsert."""

    company_name: str
    job_role: str
    employment_type: str
    source_sheet: str
    row_index: int
    location: Optional[str] = None
    experience: Optional[str] = None
    required_skills: list[str] = field(default_factory=list)
    job_link: Optional[str] = None
    posted_date: Optional[date] = None
    status: Optional[str] = None
    dedupe_hash: str = ""
    raw_metadata: dict = field(default_factory=dict)


@dataclass
class ETLStats:
    """Structured metrics emitted at end of seed run."""

    sheets_processed: int = 0
    rows_read: int = 0
    rows_transformed: int = 0
    rows_valid: int = 0
    rows_failed_validation: int = 0
    rows_duplicate: int = 0
    companies_inserted: int = 0
    companies_reused: int = 0
    job_roles_inserted: int = 0
    job_roles_updated: int = 0
    skills_indexed: int = 0
    errors: list[str] = field(default_factory=list)

    def summary(self) -> dict[str, int]:
        return {
            "sheets_processed": self.sheets_processed,
            "rows_read": self.rows_read,
            "rows_transformed": self.rows_transformed,
            "rows_valid": self.rows_valid,
            "rows_failed_validation": self.rows_failed_validation,
            "rows_duplicate": self.rows_duplicate,
            "companies_inserted": self.companies_inserted,
            "companies_reused": self.companies_reused,
            "job_roles_inserted": self.job_roles_inserted,
            "job_roles_updated": self.job_roles_updated,
            "skills_indexed": self.skills_indexed,
            "error_count": len(self.errors),
        }
