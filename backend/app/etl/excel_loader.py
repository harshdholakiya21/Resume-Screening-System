"""
Excel ingestion — Stage 1 of ETL pipeline.

Flow: workbook → pandas DataFrames → RawJobRow list

Reads `app/datasets/IT Companies Hiring Sheet.xlsx` with openpyxl engine.
Maps heterogeneous column headers across sheets into a canonical schema.
"""

import logging
from pathlib import Path
from typing import Iterator

import pandas as pd

from app.etl.types import RawJobRow

logger = logging.getLogger(__name__)

# Sheets ingested by default (Misc included for completeness)
DEFAULT_SHEETS: dict[str, str] = {
    "Interns Hiring": "intern",
    "Full Time Roles (Freshers)": "full_time_fresher",
    "Working Professionals": "professional",
    "Misc": "misc",
}

# Canonical field → possible Excel header variants (trimmed matching applied)
COLUMN_ALIASES: dict[str, list[str]] = {
    "company_name": ["Company Name", "company name", "Company"],
    "job_role": ["Job Role", "job role", "Role", "Position"],
    "job_link": [" Source link page", "Source link page", "Source Link", "Job Link", "Link"],
    "location": ["Job Location ", "Job Location", "Location"],
    "experience": ["Experience Required", "Experience", "Exp Required"],
    "skills_raw": ["Skills Required", "Skills", "Required Skills"],
    "posted_date_raw": ["Date", "Date of Job posting", "Posting Date"],
    "status": ["Status"],
}


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Strip whitespace from column names for reliable alias resolution."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    return df


def _resolve_column(df: pd.DataFrame, canonical: str) -> str | None:
    aliases = COLUMN_ALIASES.get(canonical, [])
    for alias in aliases:
        if alias in df.columns:
            return alias
        if alias.strip() in df.columns:
            return alias.strip()
    for col in df.columns:
        if col.lower() == canonical.replace("_", " "):
            return col
    return None


def _cell_str(value) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    return text if text and text.lower() != "nan" else None


class ExcelLoader:
    """Load hiring data from the IT companies Excel workbook."""

    def __init__(self, file_path: Path, sheets: dict[str, str] | None = None):
        self.file_path = Path(file_path)
        self.sheets = sheets or DEFAULT_SHEETS

    def load_workbook(self) -> dict[str, pd.DataFrame]:
        if not self.file_path.exists():
            raise FileNotFoundError(f"Dataset not found: {self.file_path}")

        logger.info("Loading workbook: %s", self.file_path)
        result: dict[str, pd.DataFrame] = {}

        with pd.ExcelFile(self.file_path, engine="openpyxl") as workbook:
            for sheet_name, employment_type in self.sheets.items():
                if sheet_name not in workbook.sheet_names:
                    logger.warning("Sheet missing, skipping: %s", sheet_name)
                    continue
                df = pd.read_excel(workbook, sheet_name=sheet_name, dtype=str)
                df = _normalize_columns(df)
                df = df.dropna(how="all")
                result[sheet_name] = df
                logger.info(
                    "Loaded sheet '%s' (%s): %d rows",
                    sheet_name,
                    employment_type,
                    len(df),
                )
        return result

    def iter_raw_rows(self) -> Iterator[RawJobRow]:
        """Yield raw rows from all configured sheets."""
        frames = self.load_workbook()
        for sheet_name, df in frames.items():
            employment_type = self.sheets[sheet_name]
            col_map = {k: _resolve_column(df, k) for k in COLUMN_ALIASES}

            for idx, row in df.iterrows():
                yield RawJobRow(
                    source_sheet=sheet_name,
                    employment_type=employment_type,
                    row_index=int(idx) if isinstance(idx, int) else 0,
                    company_name=_cell_str(row.get(col_map["company_name"])) if col_map["company_name"] else None,
                    job_role=_cell_str(row.get(col_map["job_role"])) if col_map["job_role"] else None,
                    job_link=_cell_str(row.get(col_map["job_link"])) if col_map["job_link"] else None,
                    location=_cell_str(row.get(col_map["location"])) if col_map["location"] else None,
                    experience=_cell_str(row.get(col_map["experience"])) if col_map["experience"] else None,
                    skills_raw=_cell_str(row.get(col_map["skills_raw"])) if col_map["skills_raw"] else None,
                    posted_date_raw=row.get(col_map["posted_date_raw"]) if col_map["posted_date_raw"] else None,
                    status=_cell_str(row.get(col_map["status"])) if col_map["status"] else None,
                )

    def count_rows(self) -> int:
        return sum(len(df) for df in self.load_workbook().values())
