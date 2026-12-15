"""Legacy extracted_details JSON shapes must not break list/get resume APIs."""

from app.schemas.resume import ExtractedResumeDetailsSchema


def test_extracted_details_accepts_flat_skills_list():
    raw = {
        "personal_info": {"full_name": "Test"},
        "skills": ["Python", "React", "SQL"],
        "education": [],
        "experience": [],
    }
    schema = ExtractedResumeDetailsSchema.model_validate(raw)
    assert schema.skills.tools == ["Python", "React", "SQL"]


def test_extracted_details_accepts_skills_flat_key():
    raw = {
        "skills_flat": ["Node.js", "JWT"],
    }
    schema = ExtractedResumeDetailsSchema.model_validate(raw)
    assert schema.skills.tools == ["Node.js", "JWT"]
