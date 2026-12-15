from app.etl.transformers import parse_skills, normalize_job_link, build_dedupe_hash
from app.etl.types import RawJobRow
from app.etl.transformers import transform_row


def test_parse_skills_comma_separated():
    skills = parse_skills("Python, React.js, Node.js")
    assert "python" in skills
    assert "react.js" in skills
    assert "node.js" in skills


def test_parse_skills_deduplicates():
    skills = parse_skills("Python, python, PYTHON")
    assert skills.count("python") == 1


def test_normalize_job_link_rejects_placeholder():
    assert normalize_job_link("Link") is None
    assert normalize_job_link("https://example.com/jobs/1") == "https://example.com/jobs/1"


def test_transform_row_skips_empty():
    raw = RawJobRow(source_sheet="Interns Hiring", employment_type="intern", row_index=0)
    assert transform_row(raw) is None


def test_dedupe_hash_stable():
    h1 = build_dedupe_hash("Google", "SWE", "Remote", None)
    h2 = build_dedupe_hash("google", "swe", "remote", None)
    assert h1 == h2
