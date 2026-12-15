"""
Legacy entry point — delegates to modular resume_parser.

Prefer: app.utils.resume_parser.parse_resume_file
"""

from pathlib import Path

from app.utils.resume_parser import parse_resume_file
from app.utils.text_cleaner import clean_resume_text


def extract_text_from_file(file_path: Path) -> str:
    """Extract and clean plain text from PDF or DOCX resume files."""
    file_type = "pdf" if file_path.suffix.lower() == ".pdf" else "docx"
    result = parse_resume_file(file_path, file_type)
    return clean_resume_text(result.text)
