"""
DOCX resume text extraction using python-docx.

Parsing workflow:
  1. Paragraph text (body content)
  2. Table cells (common in resume templates)
"""

import logging
from pathlib import Path

from app.utils.exceptions import CorruptedFileError
from app.utils.pdf_parser import ParseResult

logger = logging.getLogger(__name__)


def extract_text_from_docx(file_path: Path) -> ParseResult:
    """Extract text from DOCX including paragraphs and tables."""
    try:
        from docx import Document
        from docx.opc.exceptions import PackageNotFoundError
    except ImportError as exc:
        raise CorruptedFileError("python-docx is not installed") from exc

    try:
        doc = Document(str(file_path))
    except PackageNotFoundError as exc:
        raise CorruptedFileError("Invalid or corrupted DOCX file") from exc
    except Exception as exc:
        logger.exception("DOCX parse error: %s", file_path.name)
        raise CorruptedFileError(f"Could not open DOCX: {exc}") from exc

    parts: list[str] = []

    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if text:
            parts.append(text)

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                parts.append(" | ".join(row_cells))

    combined = "\n".join(parts)
    if not combined.strip():
        raise CorruptedFileError("DOCX contains no extractable text")

    # DOCX has no fixed page concept; estimate from content length
    estimated_pages = max(1, len(combined) // 3000)

    return ParseResult(
        text=combined,
        pages=estimated_pages,
        parser_used="python-docx",
    )
