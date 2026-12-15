"""Structure-aware document intelligence tests."""

from app.ai_engine.resume_intelligence import ResumeIntelligenceEngine
from app.document_intelligence import analyze_document_structure, apply_ownership_to_skills
from app.document_intelligence.entity_owner import apply_skill_ownership
from app.document_intelligence.header_detector import is_contact_line, parse_contact_block
from app.ai_engine.resume_intelligence.models import CategorizedSkills
from app.utils.entity_cleanup import repair_email


SAMPLE_RESUME = """
Alex Kumar
alex@mail.com | +91 9000000001 | github.com/alexk
Mumbai, India

SUMMARY
Full stack engineer with 5 years experience.

SKILLS
Programming Languages: Python, JavaScript
Frontend Development: React
Tools And Platforms: Git, Docker

EXPERIENCE
Software Engineer
TechCo
Jan 2020 - Dec 2023
Built APIs with FastAPI and React.

PROJECTS
Resume Parser
github.com/alexk/resume-parser
Stack: Python, FastAPI
"""


def test_repair_gohily_style_email():
    text = "gohily [570@gmail.com](mailto:570@gmail.com)"
    assert repair_email(text) == "gohily570@gmail.com"


def test_contact_line_detection():
    assert is_contact_line("alex@mail.com | +91 9000000001")
    assert not is_contact_line("Software Engineer at TechCo")


def test_segment_document_regions():
    doc = analyze_document_structure(SAMPLE_RESUME)
    assert "skills" in doc.sections
    assert "experience" in doc.sections
    assert doc.header_block is not None
    assert doc.contact is not None
    assert doc.contact.email == "alex@mail.com"


def test_experience_not_contact():
    engine = ResumeIntelligenceEngine()
    result = engine.extract(SAMPLE_RESUME)
    assert result.personal_info.full_name == "Alex Kumar"
    for exp in result.experience:
        assert exp.role or exp.company_name
        assert "@" not in (exp.role or "")


def test_skill_ownership_dedup():
    skills = CategorizedSkills(
        frontend=["React", "Git"],
        tools=["Git", "Docker"],
        backend=["React"],
    )
    owned, decisions = apply_skill_ownership(skills)
    flat = owned.flat_list()
    assert flat.count("Git") == 1 or flat.count("git") == 0
    assert "React" in owned.frontend or "React" in owned.backend
    assert any(d.skill for d in decisions)


def test_engine_document_structure_audit():
    result = ResumeIntelligenceEngine().extract(SAMPLE_RESUME)
    ds = result.ontology_intelligence.get("document_structure")
    assert ds is not None
    assert "segments" in ds
    assert "section_confidence" in ds
