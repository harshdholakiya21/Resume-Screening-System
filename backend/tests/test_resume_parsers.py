"""Unit tests for resume text cleaning and validation."""

import pytest

from app.utils.exceptions import FileTooLargeError, UnsupportedFileTypeError
from app.utils.file_validator import ALLOWED_EXTENSIONS, validate_upload_file
from app.utils.text_cleaner import clean_resume_text, normalize_encoding


class FakeUpload:
    def __init__(self, filename: str, content_type: str = "application/pdf"):
        self.filename = filename
        self.content_type = content_type


def test_clean_resume_text_preserves_paragraphs():
    raw = "John Doe\n\n\n\nSoftware Engineer\n\n  Python   developer"
    cleaned = clean_resume_text(raw)
    assert "John Doe" in cleaned
    assert "Software Engineer" in cleaned
    assert "\n\n\n" not in cleaned


def test_normalize_encoding_strips_nulls():
    assert normalize_encoding("hello\x00world") == "helloworld"


def test_validate_rejects_unsupported_extension():
    upload = FakeUpload("resume.exe", "application/octet-stream")
    with pytest.raises(UnsupportedFileTypeError):
        validate_upload_file(upload, b"fake")


def test_validate_rejects_oversized_file(monkeypatch):
    from app.config import get_settings

    get_settings.cache_clear()
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "1")
    get_settings.cache_clear()
    settings = get_settings()
    upload = FakeUpload("resume.pdf")
    big = b"x" * (settings.max_upload_size_mb * 1024 * 1024 + 1)
    with pytest.raises(FileTooLargeError):
        validate_upload_file(upload, big)
    get_settings.cache_clear()


def test_allowed_extensions():
    assert ".pdf" in ALLOWED_EXTENSIONS
    assert ".docx" in ALLOWED_EXTENSIONS
