"""Experience block splitting — multiple jobs without double newlines."""

from app.ai_engine.resume_intelligence import ResumeIntelligenceEngine
from app.ai_engine.resume_intelligence.section_parser import split_experience_blocks

TWO_JOBS_SINGLE_GAP = """
Senior Software Engineer
Tech Corp
Jan 2021 - Present
- Built REST APIs with FastAPI
Software Developer Intern
Startup Labs
Jun 2019 - Dec 2020
- Developed React dashboards
"""

TWO_JOBS_NO_BLANK = """
Senior Software Engineer
Tech Corp
Jan 2021 - Present
- Built REST APIs
Software Developer
StartupXYZ
2018 - 2020
- Node.js backends
"""


def test_split_experience_blocks_finds_two_jobs():
    blocks = split_experience_blocks(TWO_JOBS_SINGLE_GAP)
    assert len(blocks) >= 2


def test_split_experience_blocks_no_blank_line_between_jobs():
    blocks = split_experience_blocks(TWO_JOBS_NO_BLANK)
    assert len(blocks) >= 2


def test_engine_extracts_two_experience_entries():
    sample = f"""
Alex Dev
alex@test.com

EXPERIENCE
{TWO_JOBS_NO_BLANK}

EDUCATION
B.Tech Computer Science
State University
2020
"""
    result = ResumeIntelligenceEngine().extract(sample)
    assert len(result.experience) >= 2, result.experience
    roles = {e.role for e in result.experience if e.role}
    assert any("intern" in (r or "").lower() or "developer" in (r or "").lower() for r in roles)
