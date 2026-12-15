"""
PDF resume text extraction.

Parsing workflow:
  1. pdfplumber (primary) — strong layout/text extraction
  2. PyMuPDF/fitz (fallback) — handles some corrupted or scanned PDFs better

Returns text + page count for storage and NLP pipeline metadata.
"""

import logging
import warnings
from dataclasses import dataclass
from pathlib import Path

from app.utils.exceptions import CorruptedFileError

logger = logging.getLogger(__name__)


@dataclass
class ParseResult:
    text: str
    pages: int
    parser_used: str


def extract_text_from_pdf(file_path: Path) -> ParseResult:
    """Extract text from PDF with primary/fallback parsers."""
    errors: list[str] = []

    try:
        return _extract_with_pdfplumber(file_path)
    except Exception as exc:
        errors.append(f"pdfplumber: {exc}")
        logger.warning("pdfplumber failed for %s: %s", file_path.name, exc)

    try:
        return _extract_with_pymupdf(file_path)
    except Exception as exc:
        errors.append(f"pymupdf: {exc}")
        logger.warning("PyMuPDF failed for %s: %s", file_path.name, exc)

    logger.error("All PDF parsers failed: %s", errors)
    raise CorruptedFileError(
        "Could not extract text from PDF. The file may be corrupted, encrypted, or image-only."
    )


def _extract_with_pdfplumber(file_path: Path) -> ParseResult:
    import pdfplumber

    pages_text: list[str] = []
    page_count = 0
    # pdfminer emits benign CropBox warnings on some PDFs
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*CropBox.*")
        warnings.filterwarnings("ignore", category=UserWarning, module="pdfminer")
        with pdfplumber.open(str(file_path)) as pdf:
            page_count = len(pdf.pages)
            if page_count == 0:
                raise CorruptedFileError("PDF has no pages")
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                pages_text.append(page_text.strip())

    combined = "\n\n".join(t for t in pages_text if t)
    if not combined.strip():
        raise CorruptedFileError("PDF contains no extractable text")

    return ParseResult(
        text=combined,
        pages=page_count,
        parser_used="pdfplumber",
    )


def _extract_with_pymupdf(file_path: Path) -> ParseResult:
    import fitz  # PyMuPDF

    pages_text: list[str] = []
    page_count = 0
    with fitz.open(str(file_path)) as doc:
        page_count = doc.page_count
        if page_count == 0:
            raise CorruptedFileError("PDF has no pages")
        for page in doc:
            pages_text.append(page.get_text().strip())

    combined = "\n\n".join(t for t in pages_text if t)
    if not combined.strip():
        raise CorruptedFileError("PDF contains no extractable text")

    return ParseResult(
        text=combined,
        pages=page_count,
        parser_used="pymupdf",
    )
