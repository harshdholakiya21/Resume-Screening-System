"""Tests for NLP normalization and false-positive rejection."""

from app.ai_engine.resume_intelligence.normalization import (
    clean_email,
    normalize_skill,
    normalize_skills_list,
)
from app.ai_engine.resume_intelligence.post_processor import refine_intelligence_result
from app.ai_engine.resume_intelligence import ResumeIntelligenceEngine
from app.utils.text_cleaner import clean_resume_text

SAMPLE = """
JOHN DOE
john.doe @ gmail . com
SKILLS
summary, projects, education, python, ANSYS, teamwork, harshraj, 2023, ci, cd
EXPERIENCE
Engineer at Acme
2020 - 2023
EDUCATION
B.Tech
State University
2019
EDUCATION
B.Tech
State University
2019
"""


def test_rejects_false_positive_skills():
    assert normalize_skill("summary") is None
    assert normalize_skill("projects") is None
    assert normalize_skill("2023") is None
    assert normalize_skill("ci") is None
    assert normalize_skill("cd") is None
    assert normalize_skill("b.") is None
    assert normalize_skill("python") == "python"
    assert normalize_skill("ANSYS") == "ansys"


def test_clean_email_spacing():
    assert clean_email("contact: john.doe @ gmail . com") == "john.doe@gmail.com"


def test_dedupe_education():
    text = clean_resume_text(SAMPLE)
    result = refine_intelligence_result(ResumeIntelligenceEngine().extract(text))
    assert len(result.education) == 1


def test_normalize_skills_list_dedupes():
    out = normalize_skills_list(["Python", "python", "summary", "react"])
    assert "python" in out
    assert "react" in out
    assert "summary" not in out
