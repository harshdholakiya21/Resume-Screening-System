"""
Resume parsing orchestrator — routes file type to specialized parsers.

End-to-end flow:
  saved file on disk → parse_resume_file() → ParseResult → clean_resume_text() in service
"""

import logging
from pathlib import Path

from app.utils.docx_parser import extract_text_from_docx
from app.utils.exceptions import UnsupportedFileTypeError
from app.utils.pdf_parser import ParseResult, extract_text_from_pdf

logger = logging.getLogger(__name__)


def parse_resume_file(file_path: Path, file_type: str) -> ParseResult:
    """
    Parse resume by file type (pdf | docx).

    Returns ParseResult ready for text cleaning and NLP pipeline.
    """
    suffix = file_path.suffix.lower()
    logger.info("Parsing resume: %s (type=%s)", file_path.name, file_type)

    if file_type == "pdf" or suffix == ".pdf":
        return extract_text_from_pdf(file_path)

    if file_type == "docx" or suffix == ".docx":
        return extract_text_from_docx(file_path)

    raise UnsupportedFileTypeError(f"Cannot parse file type: {file_type}")
