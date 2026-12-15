"""Unit tests for resume validation, cleaning, and intelligence facade."""

import pytest

from app.utils.exceptions import FileTooLargeError, UnsupportedFileTypeError
from app.utils.file_validator import ALLOWED_EXTENSIONS, validate_upload_file
from app.utils.resume_details_extractor import ResumeDetailsExtractor
from app.utils.text_cleaner import clean_resume_text, normalize_encoding

SAMPLE = """
John Doe
Senior Python Developer
john.doe@email.com | +1 (555) 123-4567

SKILLS
Python, FastAPI, PostgreSQL, Docker, AWS

EXPERIENCE
Senior Software Engineer
Acme Corp
Jan 2020 - Present
Built REST APIs with FastAPI.

EDUCATION
Bachelor of Science in Computer Science
State University
2017
"""


class FakeUpload:
    def __init__(self, filename: str, content_type: str = "application/pdf"):
        self.filename = filename
        self.content_type = content_type


def test_clean_resume_text_preserves_paragraphs():
    raw = "John Doe\n\n\n\nSoftware Engineer\n\n  Python   developer"
    cleaned = clean_resume_text(raw)
    assert "John Doe" in cleaned
    assert "\n\n\n" not in cleaned


def test_normalize_encoding_strips_nulls():
    assert normalize_encoding("hello\x00world") == "helloworld"


def test_validate_rejects_unsupported_extension():
    upload = FakeUpload("resume.exe", "application/octet-stream")
    with pytest.raises(UnsupportedFileTypeError):
        validate_upload_file(upload, b"fake")


def test_allowed_extensions():
    assert ".pdf" in ALLOWED_EXTENSIONS
    assert ".docx" in ALLOWED_EXTENSIONS


def test_details_extractor_facade():
    details = ResumeDetailsExtractor().extract(SAMPLE)
    assert details.full_name == "John Doe"
    assert details.email == "john.doe@email.com"
    assert any(s.lower() == "python" for s in details.skills)
    assert details.intelligence is not None
    assert "personal_info" in details.to_dict()
