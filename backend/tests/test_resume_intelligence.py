"""Tests for Resume Intelligence Engine v2."""

from app.ai_engine.resume_intelligence import ResumeIntelligenceEngine

SAMPLE = """
Jane Smith
Full Stack Developer
jane.smith@email.com | +91 9876543210
Bangalore, India
linkedin.com/in/janesmith | github.com/janesmith

SUMMARY
Full stack engineer with AI and cloud experience.

SKILLS
Python, React, Node.js, PostgreSQL, AWS, Docker, Machine Learning, Leadership

EXPERIENCE
Senior Software Engineer
Tech Corp
Jan 2021 - Present
- Built REST APIs with FastAPI and PostgreSQL
- Deployed microservices on AWS using Docker and Kubernetes

Software Developer
StartupXYZ
2018 - 2020
Developed React dashboards and Node.js backends.

EDUCATION
Bachelor of Technology in Computer Science
ABC University
CGPA: 8.5/10
2018

PROJECTS
Resume Parser AI
Built NLP pipeline with Python and spaCy.
https://github.com/janesmith/resume-ai

CERTIFICATIONS
AWS Certified Developer
Amazon Web Services
2022

ACHIEVEMENTS
Winner - National Hackathon 2020
leetcode.com/janesmith
"""


def test_intelligence_extracts_structured_sections():
    result = ResumeIntelligenceEngine().extract(SAMPLE)
    assert result.personal_info.full_name == "Jane Smith"
    assert result.personal_info.email == "jane.smith@email.com"
    assert len(result.experience) >= 1
    assert len(result.education) >= 1
    assert len(result.projects) >= 1
    flat_lower = [s.lower() for s in result.skills.flat_list()]
    assert "python" in flat_lower
    assert len(result.skills.flat_list()) >= 5


def test_categorized_skills():
    result = ResumeIntelligenceEngine().extract(SAMPLE)
    flat_lower = [s.lower() for s in result.skills.flat_list()]
    assert "react" in flat_lower
    assert "postgresql" in flat_lower
    assert result.extraction_meta.overall_confidence > 0


def test_domains_inference():
    result = ResumeIntelligenceEngine().extract(SAMPLE)
    assert len(result.domains) >= 1


def test_backward_compat_dict():
    result = ResumeIntelligenceEngine().extract(SAMPLE)
    d = result.to_dict()
    assert d["full_name"] == "Jane Smith"
    assert any(s.lower() == "python" for s in d["skills_flat"])
    assert "personal_info" in d
    assert "skills" in d


def test_certifications_and_achievements():
    result = ResumeIntelligenceEngine().extract(SAMPLE)
    assert len(result.certifications) >= 1
    assert len(result.achievements) >= 1
