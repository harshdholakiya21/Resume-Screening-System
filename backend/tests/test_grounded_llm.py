"""Grounded LLM context — must bundle DB/dataset facts."""

from types import SimpleNamespace

from app.ai_engine.grounded_context import build_screening_context, GROUNDED_SYSTEM_PROMPT
from app.ai_engine.matching.types import MatchReport
from app.ai_engine.llm_client import _validate_grounded_output


def test_build_screening_context_includes_dataset_source():
    resume = SimpleNamespace(
        id=1,
        candidate_name="Alex Dev",
        extracted_skills=["Python", "React"],
        domains=[],
        extracted_details={
            "ontology_intelligence": {
                "direct_matches": [{"canonical_name": "Python"}],
            },
            "experience": [{"role": "Backend Intern", "company_name": "StartupCo"}],
        },
    )
    job = SimpleNamespace(
        id=2,
        title="Acme Corp — Full Stack Intern",
        required_skills=["Python", "JavaScript"],
        preferred_skills=[],
        jd_parsed={
            "screening_template": {
                "job_role_id": 99,
                "company_name": "Acme Corp",
                "source_sheet": "Interns Hiring",
                "employment_type": "intern",
            }
        },
    )
    report = MatchReport(
        overall_score=72.5,
        matched_skills=["Python"],
        missing_skills=["JavaScript"],
        recommendations=["Good fit — schedule technical screen"],
        score_components={"required_skills": 50.0, "role_fit": 65.0},
    )

    ctx = build_screening_context(
        resume,
        job,
        match_score=0,
        matched_skills=[],
        missing_skills=[],
        report=report,
    )
    block = ctx.to_prompt_block()

    assert "hiring_dataset" in ctx.dataset_source
    assert "Acme Corp" in block
    assert "72.5" in block or "72.5" in str(ctx.overall_match_score)
    assert "Python" in block
    assert "GROUNDED" not in block  # JSON only in prompt assembly
    assert "python" in ctx.allowed_terms or "Python" in ctx.matched_skills


def test_build_screening_context_accepts_report_only():
    resume = SimpleNamespace(
        id=3,
        candidate_name="Test User",
        extracted_skills=["React"],
        domains=[],
        extracted_details={},
    )
    job = SimpleNamespace(
        id=4,
        title="Co — Full Stack Developer",
        required_skills=["React", "Node.js"],
        preferred_skills=[],
        jd_parsed={"screening_template": {"company_name": "Co"}},
    )
    report = MatchReport(
        overall_score=81.0,
        matched_skills=["React"],
        missing_skills=["Node.js"],
        recommendations=[],
        score_components={},
    )
    ctx = build_screening_context(resume, job, report=report)
    assert ctx.overall_match_score == 81.0
    assert ctx.matched_skills == ["React"]
    assert ctx.missing_skills == ["Node.js"]


def test_grounded_system_prompt_forbids_invention():
    assert "Do NOT invent" in GROUNDED_SYSTEM_PROMPT
    assert "PostgreSQL" in GROUNDED_SYSTEM_PROMPT or "database" in GROUNDED_SYSTEM_PROMPT.lower()


def test_validate_rejects_wrong_score():
    from app.ai_engine.grounded_context import ScreeningGroundedContext

    ctx = ScreeningGroundedContext(
        resume_id=1,
        job_id=2,
        candidate_name="Test",
        job_title="Role",
        company_name="Co",
        overall_match_score=81.0,
        matched_skills=["Python"],
        missing_skills=[],
        required_skills=["Python"],
        preferred_skills=[],
        recommendations=[],
        score_components={},
        inferred_strengths=[],
        candidate_domains=[],
        experience_titles=[],
        project_technologies=[],
        ontology_skills=["Python"],
        dataset_source="test",
        employment_type=None,
        location=None,
        allowed_terms={"python", "test", "co", "role"},
    )
    assert not _validate_grounded_output(
        "Great candidate at 45% with Kubernetes expertise.", ctx
    )
    assert _validate_grounded_output(
        "Strong 81% match on Python for this intern role.", ctx
    )
