"""
Upload validation — extension and size checks before parsing.
"""

from pathlib import Path

from fastapi import UploadFile

from app.config import get_settings
from app.utils.exceptions import (
    CorruptedFileError,
    FileTooLargeError,
    UnsupportedFileTypeError,
)

ALLOWED_EXTENSIONS = frozenset({".pdf", ".docx"})
ALLOWED_CONTENT_TYPES = frozenset({
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
})


def validate_upload_file(file: UploadFile, content: bytes) -> tuple[str, str]:
    """
    Validate uploaded resume file.

    Returns:
        (extension, file_type) where file_type is 'pdf' or 'docx'
    """
    settings = get_settings()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024

    if len(content) == 0:
        raise CorruptedFileError("Uploaded file is empty")

    if len(content) > max_bytes:
        raise FileTooLargeError(
            f"File size {len(content) / (1024 * 1024):.2f} MB exceeds "
            f"limit of {settings.max_upload_size_mb} MB"
        )

    original = file.filename or ""
    suffix = Path(original).suffix.lower()

    if suffix not in ALLOWED_EXTENSIONS:
        raise UnsupportedFileTypeError(
            f"Allowed types: {', '.join(sorted(ALLOWED_EXTENSIONS))}. Got: {suffix or 'unknown'}"
        )

    content_type = (file.content_type or "").lower()
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        # Allow if extension is valid (some clients send octet-stream)
        if content_type not in {"application/octet-stream", "binary/octet-stream"}:
            pass  # extension check is authoritative

    file_type = "pdf" if suffix == ".pdf" else "docx"
    return suffix, file_type
