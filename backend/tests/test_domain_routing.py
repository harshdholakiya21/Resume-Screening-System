"""Domain-first routing — aerospace must not rank highly on web/JS roles."""

from app.ai_engine.matching.domain_routing import (
    build_candidate_domain_context,
    classify_job_role_intelligence,
    evaluate_domain_gate,
    prefilter_role_score,
    apply_domain_score_adjustment,
    CandidateDomainContext,
)


def _aerospace_candidate() -> CandidateDomainContext:
    return build_candidate_domain_context(
        extracted_domains=["Aerospace Engineering", "Mechanical Engineering"],
        resume_text=(
            "Aerospace engineering student with ANSYS CFD FEA structural analysis "
            "aircraft propulsion avionics CATIA nastran"
        ),
        skills=["c++", "python", "git", "ansys", "cfd", "fea", "catia"],
        experience_titles=["Aerospace Engineering Intern"],
    )


def test_aerospace_hard_gates_javascript_developer_role():
    cand = _aerospace_candidate()
    assert cand.primary_family == "aerospace"
    job = classify_job_role_intelligence(
        "Javascript Developer",
        ["javascript", "html", "css", "git"],
    )
    assert job.primary_domain == "software"
    gate = evaluate_domain_gate(cand, job, role_title="Javascript Developer")
    assert gate.hard_reject or gate.gate_factor < 0.35


def test_aerospace_prefilter_scores_higher_for_aerospace_role():
    cand = _aerospace_candidate()
    aero_job = classify_job_role_intelligence(
        "CFD Analysis Intern",
        ["ansys", "cfd", "fea", "structural analysis"],
    )
    web_job = classify_job_role_intelligence(
        "Web Development Intern",
        ["javascript", "react", "html", "git"],
    )
    cand_skills = {"python", "c++", "git", "ansys", "cfd", "fea", "catia"}
    aero_score, _ = prefilter_role_score(
        cand,
        aero_job,
        cand_skills,
        {"ansys", "cfd", "fea"},
        "CFD Analysis Intern",
    )
    web_score, web_gate = prefilter_role_score(
        cand,
        web_job,
        cand_skills,
        {"javascript", "react", "html"},
        "Web Development Intern",
    )
    assert aero_score > web_score
    assert web_score < 0.25 or web_gate.hard_reject


def test_domain_adjustment_caps_hard_reject_final_score():
    cand = _aerospace_candidate()
    job = classify_job_role_intelligence("MERN Stack Developer", ["mongodb", "express", "react", "node.js"])
    gate = evaluate_domain_gate(cand, job)
    final, _ = apply_domain_score_adjustment(72.0, gate, 40.0, cand)
    if gate.hard_reject:
        assert final <= 35.0


def test_classify_role_family_web_vs_aerospace():
    web = classify_job_role_intelligence("Frontend Engineer", ["react", "javascript"])
    aero = classify_job_role_intelligence("Aircraft Structures Analyst", ["ansys", "fea"])
    assert web.role_family in ("frontend", "web_development", "software_general")
    assert aero.role_family in ("aircraft_structures", "cfd_fea", "aerospace_engineering", "general")
    assert aero.primary_domain == "aerospace"
