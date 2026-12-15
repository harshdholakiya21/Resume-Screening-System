"""Tests for ontology-aware semantic matching."""

import pytest

from app.ai_engine.matching.semantic_matcher import SemanticMatcher
from app.ai_engine.matching.types import CandidateProfile, JobRequirements


@pytest.fixture
def matcher():
    return SemanticMatcher(threshold=0.5, domain_profile="software")


def test_semantic_match_required_skills(matcher):
    candidate = CandidateProfile(
        canonical_skills=["Python", "React", "PostgreSQL", "Docker"],
        all_skills=["Python", "React", "PostgreSQL", "Docker"],
    )
    job = JobRequirements(
        title="Full Stack Engineer",
        required_skills=["python", "react", "postgresql"],
        preferred_skills=["docker", "kubernetes"],
    )
    report = matcher.match(candidate, job)

    assert report.overall_score >= 50
    assert len(report.matched_skills) >= 2
    assert report.to_dict()["overall_score"] == report.overall_score
    assert "required_skills" in report.score_breakdown


def test_inferred_strength_fastapi_implies_python(matcher):
    candidate = CandidateProfile(
        canonical_skills=["FastAPI"],
        inferred_skills=["Python"],
        all_skills=["FastAPI", "Python"],
    )
    job = JobRequirements(
        required_skills=["Python", "FastAPI"],
        preferred_skills=[],
    )
    report = matcher.match(candidate, job)
    assert "Python" in report.matched_skills or "Fastapi" in report.matched_skills


def test_gap_analysis_and_recommendations(matcher):
    candidate = CandidateProfile(
        canonical_skills=["Python"],
        all_skills=["Python"],
    )
    job = JobRequirements(
        required_skills=["Python", "Kubernetes", "AWS"],
        domain_profile="software",
    )
    report = matcher.match(candidate, job)

    assert len(report.missing_skills) >= 1
    assert report.gap_analysis.get("missing_skills")
    assert len(report.recommendations) >= 1
    assert any("Kubernetes" in r or "Missing" in r for r in report.recommendations)


def test_aerospace_domain_profile():
    matcher = SemanticMatcher(domain_profile="aerospace")
    candidate = CandidateProfile(
        canonical_skills=["ANSYS", "MATLAB"],
        domains=["Aerospace"],
        all_skills=["ANSYS", "MATLAB"],
    )
    job = JobRequirements(
        required_skills=["ANSYS"],
        domains=["Aerospace"],
        domain_profile="aerospace",
    )
    report = matcher.match(candidate, job)
    assert report.overall_score > 0


def test_match_legacy_compat(matcher):
    score, matched, missing, breakdown = matcher.match_legacy(
        ["reactjs", "python", "docker"],
        ["React", "Python"],
        ["Kubernetes"],
    )
    assert score > 0
    assert breakdown.get("overall") == score
