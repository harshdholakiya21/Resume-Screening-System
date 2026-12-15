"""Tests for hybrid resume persistence layer."""

from app.ai_engine.resume_intelligence import ResumeIntelligenceEngine
from app.models.resume import Resume
from app.services.resume_persistence import apply_intelligence_to_resume

SAMPLE = """
Alex Kumar
alex@mail.com | +91 9000000001
Mumbai, India

SKILLS
Python, React, AWS, Docker

EXPERIENCE
Engineer
TechCo
2020 - 2023
Built APIs with FastAPI.

EDUCATION
B.Tech Computer Science
IIT Bombay
2019
"""


def test_apply_intelligence_populates_normalized_fields():
    intel = ResumeIntelligenceEngine().extract(SAMPLE)
    resume = Resume(
        original_filename="t.pdf",
        file_type="pdf",
        file_path="/tmp/t.pdf",
        raw_text=SAMPLE,
        resume_text=SAMPLE,
    )
    apply_intelligence_to_resume(resume, intel, {"parser_used": "test"})

    assert resume.candidate_name == "Alex Kumar"
    assert resume.confidence_score is not None
    assert resume.extracted_details is not None
    assert len(resume.skill_records) >= 2
    assert len(resume.experience_records) >= 1
    assert len(resume.education_records) >= 1
    skill_names = {s.skill_name.lower() for s in resume.skill_records}
    assert skill_names & {"python", "react", "aws", "docker"}
